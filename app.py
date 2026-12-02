
import os
from flask import Flask, request, jsonify, render_template_string
import math

app = Flask(__name__)


# =========================
# 最適配分を計算する部分
# =========================

def optimize(supply, budget, demands, fees, weight, floor_pct):

    minimums = [
        math.ceil(d * floor_pct / 100)
        for d in demands
    ]

    best = None
    best_total = -1
    best_score = float("inf")

    # 1kg単位で全パターンを調べる
    for a in range(minimums[0], demands[0] + 1):
        for b in range(minimums[1], demands[1] + 1):

            remaining = supply - a - b

            if remaining < minimums[2]:
                continue

            max_c = min(demands[2], remaining)

            for c in range(minimums[2], max_c + 1):

                allocation = [a, b, c]
                total = sum(allocation)

                delivery_cost = sum(
                    fees[i]
                    for i in range(3)
                    if allocation[i] > 0
                )

                if delivery_cost > budget:
                    continue

                rates = [
                    allocation[i] / demands[i]
                    for i in range(3)
                ]

                fairness_gap = max(rates) - min(rates)

                cost_score = (
                    delivery_cost / budget
                    if budget > 0 else 0
                )

                w = weight / 100

                score = (
                    w * fairness_gap
                    + (1 - w) * cost_score
                )

                if (
                    total > best_total
                    or (
                        total == best_total
                        and score < best_score - 1e-12
                    )
                ):
                    best_total = total
                    best_score = score
                    best = {
                        "allocation": allocation,
                        "total": total,
                        "delivery_cost": delivery_cost,
                        "rates": rates,
                        "fairness_gap": fairness_gap
                    }

    if best is None:
        return None

    best["unused_food"] = supply - best["total"]
    best["unused_budget"] = budget - best["delivery_cost"]

    best["fairness_score"] = round(
        (1 - best["fairness_gap"]) * 100, 1
    )

    best["rates_percent"] = [
        round(r * 100, 1)
        for r in best["rates"]
    ]

    return best


# =========================
# Webアプリの画面
# =========================

HTML = r"""
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">

<title>フードバンク最適配分システム</title>

<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>

<style>

:root {
    --green: #244B3C;
    --green-dark: #19382D;
    --green-light: #78917C;
    --green-pale: #E8EEE7;
    --ivory: #F5F1E7;
    --white: #FFFFFF;
    --gold: #D5A45B;
    --text: #28352D;
    --muted: #718078;
    --border: #E1E5DC;
}

* {
    box-sizing: border-box;
}

body {
    font-family: "Noto Sans JP", "Yu Gothic", sans-serif;
    background: var(--ivory);
    margin: 0;
    color: var(--text);
    line-height: 1.7;
}

header {
    background: var(--green);
    color: white;
    padding: 42px 20px;
    text-align: center;
    border-bottom: 5px solid var(--gold);
}

header h1 {
    font-size: clamp(23px, 4vw, 32px);
    margin: 0 0 8px;
}

header p {
    color: #E2E9E1;
    font-size: 14px;
    margin: 0;
}

main {
    max-width: 1000px;
    margin: 35px auto;
    padding: 0 20px 40px;
}

.card {
    background: var(--white);
    padding: 26px;
    border: 1px solid var(--border);
    border-radius: 12px;
    margin-bottom: 22px;
    box-shadow: 0 3px 12px rgba(36,75,60,0.05);
}

h2 {
    color: var(--green);
    font-size: 20px;
    padding-bottom: 12px;
    margin: 0 0 20px;
    border-bottom: 2px solid var(--green-pale);
}

h3 {
    color: var(--green);
    font-size: 17px;
    margin-top: 28px;
}

p {
    color: var(--muted);
}

.grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 20px;
}

label {
    display: block;
    font-size: 14px;
    font-weight: 600;
    margin-bottom: 7px;
}

input {
    width: 100%;
    padding: 12px 14px;
    border: 1px solid #CCD5CA;
    border-radius: 7px;
    background: #FEFEFC;
    color: var(--text);
    font-size: 16px;
}

input:focus {
    outline: none;
    border-color: var(--green-light);
}

button {
    background: var(--green);
    color: white;
    border: 1px solid var(--green);
    padding: 14px 20px;
    width: 100%;
    border-radius: 7px;
    font-size: 16px;
    font-weight: 600;
    cursor: pointer;
    margin-top: 15px;
}

button:hover {
    background: var(--green-dark);
}

.result-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
}

.result {
    background: var(--green-pale);
    padding: 19px;
    border-left: 4px solid var(--green-light);
    border-radius: 7px;
    font-size: 14px;
}

.result strong {
    display: block;
    font-size: 25px;
    color: var(--green);
    margin-top: 8px;
}

table {
    width: 100%;
    border-collapse: collapse;
    color: var(--text);
    font-size: 14px;
}

th {
    background: var(--green);
    color: white;
    padding: 12px 8px;
}

td {
    padding: 12px 8px;
    border-bottom: 1px solid var(--border);
    text-align: center;
}

tr:nth-child(even) {
    background: #F7F8F4;
}

.chart-area {
    margin-top: 25px;
    position: relative;
    height: 300px;
}

.error {
    color: #B33A32;
    font-weight: 600;
}

.note {
    font-size: 13px;
    color: var(--muted);
}

@media(max-width:600px) {
    main {
        margin-top: 20px;
        padding: 0 13px 30px;
    }

    header {
        padding: 32px 15px;
    }

    .card {
        padding: 19px;
        margin-bottom: 15px;
    }

    .grid,
    .result-grid {
        grid-template-columns: 1fr;
        gap: 14px;
    }

    h2 {
        font-size: 18px;
    }

    table {
        font-size: 12px;
    }
}

</style>
</head>

<body>

<header>
    <h1>フードバンク最適配分システム</h1>
    <p>食品配分・公平性・輸送費の最適化</p>
</header>

<main>

<section class="card">
    <h2>① 基本条件</h2>

    <div class="grid">
        <div>
            <label>食品供給量（kg）</label>
            <input id="supply" type="number" value="200" min="0">
        </div>

        <div>
            <label>輸送予算（円）</label>
            <input id="budget" type="number" value="4000" min="0">
        </div>
    </div>
</section>


<section class="card">
    <h2>② 各店舗の条件</h2>

    <div class="grid">
        <div>
            <label>店舗Aの需要量（kg）</label>
            <input id="demandA" type="number" value="100" min="0">
        </div>

        <div>
            <label>店舗Aの固定配送費（円）</label>
            <input id="feeA" type="number" value="1000" min="0">
        </div>

        <div>
            <label>店舗Bの需要量（kg）</label>
            <input id="demandB" type="number" value="180" min="0">
        </div>

        <div>
            <label>店舗Bの固定配送費（円）</label>
            <input id="feeB" type="number" value="1500" min="0">
        </div>

        <div>
            <label>店舗Cの需要量（kg）</label>
            <input id="demandC" type="number" value="120" min="0">
        </div>

        <div>
            <label>店舗Cの固定配送費（円）</label>
            <input id="feeC" type="number" value="800" min="0">
        </div>
    </div>
</section>


<section class="card">
    <h2>③ 政策条件</h2>

    <div class="grid">
        <div>
            <label>公平性の重み（%）</label>
            <input id="weight" type="number" value="50" min="0" max="100">
        </div>

        <div>
            <label>最低充足率（%）</label>
            <input id="floor" type="number" value="0" min="0" max="100">
        </div>
    </div>

    <p class="note">
        公平性の重みを大きくすると、各店舗の充足率の差を小さくすることを重視します。
        最低充足率は、各店舗に必ず確保する充足率の下限です。
    </p>

    <button onclick="calculate()">最適配分を計算する</button>

    <p id="error" class="error"></p>
</section>


<section class="card" id="resultSection" style="display:none;">
    <h2>④ 最適配分の結果</h2>

    <div class="result-grid">
        <div class="result">
            配分された食品の合計
            <strong id="total"></strong>
        </div>

        <div class="result">
            使用した輸送費
            <strong id="cost"></strong>
        </div>

        <div class="result">
            公平性スコア
            <strong id="fairness"></strong>
        </div>

        <div class="result">
            残った食品
            <strong id="unused"></strong>
        </div>
    </div>

    <h3>店舗ごとの配分量</h3>

    <table>
        <thead>
            <tr>
                <th>店舗</th>
                <th>配分量</th>
                <th>需要量</th>
                <th>充足率</th>
            </tr>
        </thead>

        <tbody id="resultTable"></tbody>
    </table>

    <div class="chart-area">
        <canvas id="allocationChart"></canvas>
    </div>
</section>


<section class="card">
    <h2>⑦ シミュレーション比較</h2>

    <p>
        公平性の重みを変えて、最適配分の変化を比較します。
    </p>

    <button onclick="compareScenarios()">
        5パターンを一括比較する
    </button>

    <p id="compareError" class="error"></p>

    <div id="compareSection" style="display:none;">

        <h3>公平性の重みと配分量の比較</h3>

        <div class="chart-area">
            <canvas id="compareChart"></canvas>
        </div>

        <h3>比較結果</h3>

        <table>
            <thead>
                <tr>
                    <th>公平性の重み</th>
                    <th>店舗A</th>
                    <th>店舗B</th>
                    <th>店舗C</th>
                    <th>合計</th>
                </tr>
            </thead>

            <tbody id="compareTable"></tbody>
        </table>

    </div>
</section>

</main>

<script>
let allocationChart = null;
let compareChart = null;


function getValues() {

    return {
        supply: Number(document.getElementById("supply").value),
        budget: Number(document.getElementById("budget").value),

        demands: [
            Number(document.getElementById("demandA").value),
            Number(document.getElementById("demandB").value),
            Number(document.getElementById("demandC").value)
        ],

        fees: [
            Number(document.getElementById("feeA").value),
            Number(document.getElementById("feeB").value),
            Number(document.getElementById("feeC").value)
        ],

        weight: Number(document.getElementById("weight").value),
        floor: Number(document.getElementById("floor").value)
    };
}


function validateValues(v) {

    const numbers = [
        v.supply, v.budget,
        ...v.demands, ...v.fees,
        v.weight, v.floor
    ];

    if (numbers.some(n => !Number.isFinite(n) || n < 0)) {
        return "すべての項目に0以上の数値を入力してね。";
    }

    if (v.demands.some(d => d <= 0)) {
        return "各店舗の需要量は1以上にしてね。";
    }

    if (v.weight > 100 || v.floor > 100) {
        return "公平性の重みと最低充足率は100以下にしてね。";
    }

    if (v.demands.some(d => !Number.isInteger(d)) ||
        !Number.isInteger(v.supply)) {
        return "食品供給量と需要量は整数で入力してね。";
    }

    return null;
}


async function sendCalculation(v) {

    const response = await fetch("/optimize", {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(v)
    });

    return await response.json();
}


async function calculate() {

    const v = getValues();
    const error = validateValues(v);

    document.getElementById("error").textContent = "";

    if (error) {
        document.getElementById("error").textContent = error;
        return null;
    }

    try {

        const data = await sendCalculation(v);

        if (data.error) {
            document.getElementById("error").textContent = data.error;
            return null;
        }

        document.getElementById("resultSection").style.display = "block";

        document.getElementById("total").textContent =
            data.total + " kg";

        document.getElementById("cost").textContent =
            data.delivery_cost.toLocaleString() + " 円";

        document.getElementById("fairness").textContent =
            data.fairness_score + " 点";

        document.getElementById("unused").textContent =
            data.unused_food + " kg";

        const names = ["A", "B", "C"];

        document.getElementById("resultTable").innerHTML =
            names.map((name, i) => `
                <tr>
                    <td>店舗${name}</td>
                    <td>${data.allocation[i]} kg</td>
                    <td>${v.demands[i]} kg</td>
                    <td>${data.rates_percent[i]}%</td>
                </tr>
            `).join("");

        if (allocationChart) {
            allocationChart.destroy();
        }

        allocationChart = new Chart(
            document.getElementById("allocationChart"),
            {
                type: "bar",
                data: {
                    labels: ["店舗A", "店舗B", "店舗C"],
                    datasets: [{
                        label: "配分量（kg）",
                        data: data.allocation,
                        backgroundColor: [
                            "#244B3C",
                            "#78917C",
                            "#D5A45B"
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            beginAtZero: true
                        }
                    }
                }
            }
        );

        return data;

    } catch (e) {

        document.getElementById("error").textContent =
            "計算に失敗したよ。ページを再読み込みしてみてね。";

        return null;
    }
}


async function compareScenarios() {

    const v = getValues();
    const error = validateValues(v);

    document.getElementById("compareError").textContent = "";

    if (error) {
        document.getElementById("compareError").textContent = error;
        return;
    }

    const weights = [0, 25, 50, 75, 100];
    const results = [];

    for (const w of weights) {

        const data = await sendCalculation({
            ...v,
            weight: w
        });

        if (data.error) {
            document.getElementById("compareError").textContent =
                data.error;
            return;
        }

        results.push(data);
    }

    document.getElementById("compareSection").style.display = "block";

    document.getElementById("compareTable").innerHTML =
        results.map((r, i) => `
            <tr>
                <td>${weights[i]}%</td>
                <td>${r.allocation[0]} kg</td>
                <td>${r.allocation[1]} kg</td>
                <td>${r.allocation[2]} kg</td>
                <td>${r.total} kg</td>
            </tr>
        `).join("");

    if (compareChart) {
        compareChart.destroy();
    }

    compareChart = new Chart(
        document.getElementById("compareChart"),
        {
            type: "line",
            data: {
                labels: weights.map(w => w + "%"),
                datasets: [
                    {
                        label: "店舗A",
                        data: results.map(r => r.allocation[0]),
                        borderColor: "#244B3C",
                        backgroundColor: "#244B3C",
                        tension: 0.2
                    },
                    {
                        label: "店舗B",
                        data: results.map(r => r.allocation[1]),
                        borderColor: "#78917C",
                        backgroundColor: "#78917C",
                        tension: 0.2
                    },
                    {
                        label: "店舗C",
                        data: results.map(r => r.allocation[2]),
                        borderColor: "#D5A45B",
                        backgroundColor: "#D5A45B",
                        tension: 0.2
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        }
    );
}

</script>

</body>
</html>
"""


# =========================
# Flaskの処理
# =========================

@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/optimize", methods=["POST"])
def calculate_api():

    data = request.get_json()

    try:
        supply = int(data["supply"])
        budget = float(data["budget"])
        demands = [int(x) for x in data["demands"]]
        fees = [float(x) for x in data["fees"]]
        weight = float(data["weight"])
        floor_pct = float(data["floor"])

        if supply < 0 or budget < 0:
            return jsonify({"error": "供給量と予算は0以上にしてね。"})

        if len(demands) != 3 or len(fees) != 3:
            return jsonify({"error": "店舗の条件を確認してね。"})

        if any(d <= 0 for d in demands):
            return jsonify({"error": "需要量は1以上にしてね。"})

        if any(f < 0 for f in fees):
            return jsonify({"error": "配送費は0以上にしてね。"})

        if not 0 <= weight <= 100 or not 0 <= floor_pct <= 100:
            return jsonify({"error": "割合は0〜100で入力してね。"})

        result = optimize(
            supply, budget, demands, fees, weight, floor_pct
        )

        if result is None:
            return jsonify({
                "error": "条件を満たす配分が見つからなかったよ。最低充足率や予算を確認してね。"
            })

        return jsonify(result)

    except (ValueError, KeyError, TypeError):
        return jsonify({"error": "入力内容を確認してね。"})


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )

