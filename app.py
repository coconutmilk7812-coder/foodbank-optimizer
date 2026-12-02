
import os
import itertools
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

# 初期設定
DEMANDS_DEFAULT = [100, 180, 120]
FEES_DEFAULT = [1000, 1500, 800]


def optimize(supply, budget, demands, fees, weight, floor_pct):

    best = None
    best_total = -1
    best_score = float("inf")

    alpha = weight / 100

    # 3店舗への配分量を1kg単位で全探索
    for a, b, c in itertools.product(
        range(demands[0] + 1),
        range(demands[1] + 1),
        range(demands[2] + 1)
    ):

        allocation = [a, b, c]
        total = sum(allocation)

        # 食品供給量の制約
        if total > supply:
            continue

        # 各店舗の充足率
        rates = [
            allocation[i] / demands[i]
            for i in range(3)
        ]

        # 最低充足率の制約
        if min(rates) * 100 < floor_pct - 1e-9:
            continue

        # 固定配送費
        delivery_cost = sum(
            fees[i]
            for i in range(3)
            if allocation[i] > 0
        )

        # 輸送予算の制約
        if delivery_cost > budget:
            continue

        # 総配分量が少ない場合は採用しない
        if total < best_total:
            continue

        # 公平性の計算
        average = sum(rates) / 3

        deviation = sum(
            abs(rate - average)
            for rate in rates
        ) / 3

        # 公平性と配送費を組み合わせた評価値
        score = (
            alpha * deviation
            + (1 - alpha) * delivery_cost / budget
        )

        # 第1優先：総配分量を最大化
        # 第2優先：評価値を最小化
        if (
            total > best_total
            or score < best_score - 1e-12
        ):
            best_total = total
            best_score = score
            best = allocation

    # 実行可能な配分がない場合
    if best is None:
        return None

    allocation = best

    rates = [
        allocation[i] / demands[i]
        for i in range(3)
    ]

    delivery_cost = sum(
        fees[i]
        for i in range(3)
        if allocation[i] > 0
    )

    average = sum(rates) / 3

    fairness = 100 * (
        1 - sum(abs(r - average) for r in rates) / 3
    )

    minimum = 100 * min(rates)

    rate_sum = sum(rates)
    square_sum = sum(r ** 2 for r in rates)

    jain = (
        100 * rate_sum ** 2 / (3 * square_sum)
        if square_sum > 0 else 0
    )

    remaining = (
        100 * (1 - delivery_cost / budget)
        if budget > 0 else 0
    )

    efficiency = (
        1000 * sum(allocation) / delivery_cost
        if delivery_cost > 0 else None
    )

    return {
        "allocation": allocation,
        "rates": [r * 100 for r in rates],
        "total": sum(allocation),
        "delivery_cost": delivery_cost,
        "fairness": fairness,
        "minimum": minimum,
        "jain": jain,
        "remaining": remaining,
        "efficiency": efficiency
    }



HTML = """
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>フードバンク最適配分システム</title>

<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>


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
    font-weight: 700;
    letter-spacing: 0.04em;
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
    box-shadow: 0 3px 12px rgba(36, 75, 60, 0.05);
}

h2 {
    color: var(--green);
    font-size: 20px;
    font-weight: 700;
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
    color: var(--text);
}

input {
    width: 100%;
    padding: 12px 14px;
    border: 1px solid #CCD5CA;
    border-radius: 7px;
    background: #FEFEFC;
    color: var(--text);
    font-size: 16px;
    transition: border-color 0.2s, box-shadow 0.2s;
}

input:focus {
    outline: none;
    border-color: var(--green-light);
    box-shadow: 0 0 0 3px rgba(120, 145, 124, 0.16);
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
    transition: background 0.2s, transform 0.2s;
}

button:hover {
    background: var(--green-dark);
    transform: translateY(-1px);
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
    color: var(--text);
    font-size: 14px;
}

.result strong {
    display: block;
    font-size: 25px;
    color: var(--green);
    margin-top: 8px;
}

.error {
    color: #B33A32;
    font-weight: 600;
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
}

tr:nth-child(even) {
    background: #F7F8F4;
}

canvas {
    max-width: 100%;
    margin-top: 15px;
}

@media (max-width: 600px) {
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

    .result strong {
        font-size: 23px;
    }

    table {
        min-width: 600px;
    }
}

</head>

<body>

<header>
    <h1> フードバンク最適配分システム </h1>
    <p>食品配分・公平性・輸送費の最適化</p>
</header>

<main>

<div class="card">
    <h2>① 基本条件</h2>

    <div class="grid">
        <div>
            <label>食品供給量（kg）</label>
            <input id="supply" type="number" value="200" min="0">
        </div>

        <div>
            <label>輸送予算（円）</label>
            <input id="budget" type="number" value="4000" min="1">
        </div>
    </div>
</div>

<div class="card">
    <h2>② 各店舗の条件</h2>

    <div class="grid">
        <div>
            <label>店舗Aの需要量（kg）</label>
            <input id="dA" type="number" value="100" min="1">
        </div>

        <div>
            <label>店舗Aの固定配送費（円）</label>
            <input id="fA" type="number" value="1000" min="0">
        </div>

        <div>
            <label>店舗Bの需要量（kg）</label>
            <input id="dB" type="number" value="180" min="1">
        </div>

        <div>
            <label>店舗Bの固定配送費（円）</label>
            <input id="fB" type="number" value="1500" min="0">
        </div>

        <div>
            <label>店舗Cの需要量（kg）</label>
            <input id="dC" type="number" value="120" min="1">
        </div>

        <div>
            <label>店舗Cの固定配送費（円）</label>
            <input id="fC" type="number" value="800" min="0">
        </div>
    </div>
</div>

<div class="card">
    <h2>③ 政策条件</h2>

    <label>公平性の重み（%）</label>
    <input id="weight" type="number" value="50" min="0" max="100">

    <label style="margin-top:15px">
        最低充足率（%）
    </label>
    <input id="floor" type="number" value="0" min="0" max="100">

    <p class="note">
        公平性の重みを大きくすると、各店舗の充足率の差を小さくすることを重視します。
        最低充足率は、各店舗に必ず確保する充足率の下限です。
    </p>
</div>

<div class="card">
    <button onclick="calculate()">♡ 最適配分を計算する ♡</button>
    <p id="error" class="error"></p>
</div>

<div class="card">
    <h2>⑦ シミュレーション比較</h2>
    <p>公平性の重みを変えて、最適配分の変化を比較します。</p>

    <button onclick="compareScenarios()">
        5パターンを一括比較する
    </button>

    <p id="compareError" class="error"></p>

    <div id="comparisonResults" style="display:none">

        <div style="overflow-x:auto; margin-top:20px;">
            <table id="comparisonTable"></table>
        </div>

        <h3>店舗別配分量の比較</h3>
        <canvas id="comparisonChart"></canvas>

        <h3>配送費の比較</h3>
        <canvas id="costChart"></canvas>
    </div>
</div>

<div id="results" style="display:none">

    <div class="card">
        <h2>④ 最適配分結果</h2>
        <div class="result-grid" id="resultGrid"></div>
    </div>

    <div class="card">
        <h2>⑤ 店舗別配分量</h2>
        <canvas id="allocationChart"></canvas>
    </div>

    <div class="card">
        <h2>⑥ 店舗別充足率</h2>
        <canvas id="rateChart"></canvas>
    </div>

</div>

</main>


<script>
let allocationChart;
let rateChart;
let comparisonChart;
let costChart;

// 入力値をまとめる
function getValues() {
    return {
        supply: Number(document.getElementById("supply").value),
        budget: Number(document.getElementById("budget").value),

        demands: [
            Number(document.getElementById("dA").value),
            Number(document.getElementById("dB").value),
            Number(document.getElementById("dC").value)
        ],

        fees: [
            Number(document.getElementById("fA").value),
            Number(document.getElementById("fB").value),
            Number(document.getElementById("fC").value)
        ],

        weight: Number(document.getElementById("weight").value),
        floor: Number(document.getElementById("floor").value)
    };
}

// 入力チェック
function validateValues(v) {
    if (
        !Number.isInteger(v.supply) ||
        !Number.isInteger(v.budget) ||
        v.supply < 0 ||
        v.budget <= 0 ||
        v.demands.some(x => !Number.isInteger(x) || x <= 0) ||
        v.fees.some(x => !Number.isInteger(x) || x < 0) ||
        !Number.isFinite(v.weight) ||
        v.weight < 0 || v.weight > 100 ||
        !Number.isFinite(v.floor) ||
        v.floor < 0 || v.floor > 100
    ) {
        return "入力値を確認してね。需要量は1以上の整数、配送費は0以上の整数で入力してね。";
    }

    return "";
}


// ① 最適配分を計算
async function calculate() {

    const values = getValues();
    const error = document.getElementById("error");

    error.textContent = "";

    const validationError = validateValues(values);

    if (validationError) {
        error.textContent = validationError;
        return;
    }

    error.textContent = "計算中です…";

    try {
        const response = await fetch("/optimize", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(values)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "計算に失敗しました。");
        }

        if (!data.success) {
            document.getElementById("results").style.display = "none";
            error.textContent =
                "この条件では実行可能な配分が見つかりませんでした。";
            return;
        }

        error.textContent = "";

        document.getElementById("results").style.display = "block";

        const r = data.result;

        // 結果カード
        const items = [
            ["総配分量", r.total + " kg"],
            ["配送費", r.delivery_cost.toLocaleString() + " 円"],
            ["公平性指標", r.fairness.toFixed(2) + " %"],
            ["最低充足率", r.minimum.toFixed(2) + " %"],
            ["Jain公平性指数", r.jain.toFixed(2) + " %"],
            ["予算残存率", r.remaining.toFixed(2) + " %"],
            [
                "1000円あたりの配分量",
                r.efficiency === null
                    ? "算出不可"
                    : r.efficiency.toFixed(2) + " kg"
            ]
        ];

        document.getElementById("resultGrid").innerHTML =
            items.map(item => `
                <div class="result">
                    ${item[0]}
                    <strong>${item[1]}</strong>
                </div>
            `).join("");

        const labels = ["店舗A", "店舗B", "店舗C"];

        // 前のグラフを削除
        if (allocationChart) allocationChart.destroy();
        if (rateChart) rateChart.destroy();

        // 配分量グラフ
        allocationChart = new Chart(
            document.getElementById("allocationChart"),
            {
                type: "bar",
                data: {
                    labels: labels,
                    datasets: [{
    label: "配分量（kg）",
    data: r.allocation,
    backgroundColor: [
        "#244B3C",
        "#78917C",
        "#D5A45B"
    ],
    borderRadius: 5
}]
                },
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: "配分量（kg）"
                            }
                        }
                    }
                }
            }
        );

        // 充足率グラフ
        rateChart = new Chart(
            document.getElementById("rateChart"),
            {
                type: "bar",
                data: {
                    labels: labels,
                    datasets: [{
    label: "充足率（%）",
    data: r.rates,
    backgroundColor: [
        "#244B3C",
        "#78917C",
        "#D5A45B"
    ],
    borderRadius: 5
}]
                },
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 100,
                            title: {
                                display: true,
                                text: "充足率（%）"
                            }
                        }
                    }
                }
            }
        );

    } catch (e) {
        error.textContent = e.message;
    }
}


// ② 5パターンを比較
async function compareScenarios() {

    const values = getValues();

    const error = document.getElementById("compareError");

    error.textContent = "";

    const validationError = validateValues(values);

    if (validationError) {
        error.textContent = validationError;
        return;
    }

    error.textContent = "5パターンを計算中です…";

    document.getElementById("comparisonResults").style.display = "none";

    try {

        const response = await fetch("/compare", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(values)
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.error || "比較に失敗しました。");
        }

        const results = data.results;

        // 比較表
        const table = document.getElementById("comparisonTable");

        table.innerHTML = `
            <tr>
                <th>重み</th>
                <th>A</th>
                <th>B</th>
                <th>C</th>
                <th>配送費</th>
                <th>公平性</th>
                <th>最低充足率</th>
            </tr>
        `;

        results.forEach(r => {

            const row = document.createElement("tr");

            const values = r.feasible
                ? [
                    r.weight + "%",
                    ...r.allocation.map(x => x + "kg"),
                    r.delivery_cost.toLocaleString() + "円",
                    r.fairness.toFixed(2) + "%",
                    r.minimum.toFixed(2) + "%"
                ]
                : [
                    r.weight + "%",
                    "実行不可",
                    "実行不可",
                    "実行不可",
                    "—",
                    "—",
                    "—"
                ];

            values.forEach(value => {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            });

            table.appendChild(row);
        });

        // グラフを作り直す
        if (comparisonChart) comparisonChart.destroy();
        if (costChart) costChart.destroy();

        const labels = results.map(r => r.weight + "%");

        comparisonChart = new Chart(
            document.getElementById("comparisonChart"),
            {
                type: "line",
                data: {
                    labels: labels,
                    datasets: [
                        {
    label: "店舗A",
    data: results.map(r => r.allocation[0]),
    borderColor: "#244B3C",
    backgroundColor: "#244B3C",
    tension: 0.3
}
                        {
    label: "店舗B",
    data: results.map(r => r.allocation[0]),
    borderColor: "#244B3C",
    backgroundColor: "#244B3C",
    tension: 0.3
}
                        {
    label: "店舗C",
    data: results.map(r => r.allocation[0]),
    borderColor: "#244B3C",
    backgroundColor: "#244B3C",
    tension: 0.3
}
                    ]
                },
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true,
                            title: {
                                display: true,
                                text: "配分量（kg）"
                            }
                        }
                    }
                }
            }
        );

        costChart = new Chart(
            document.getElementById("costChart"),
            {
                type: "bar",
                data: {
                    labels: labels,
                    datasets: [{
    label: "配送費（円）",
    data: results.map(r => r.delivery_cost),
    backgroundColor: "#78917C",
    borderRadius: 5
}]
                },
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true
                        }
                    }
                }
            }
        );

        document.getElementById("comparisonResults").style.display = "block";
        error.textContent = "";

    } catch (e) {
        error.textContent = e.message;
    }
}
</script>


</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)


@app.route("/optimize", methods=["POST"])
def run_optimization():

    try:
        data = request.get_json()

        supply = int(data["supply"])
        budget = int(data["budget"])
        demands = [int(x) for x in data["demands"]]
        fees = [int(x) for x in data["fees"]]
        weight = float(data["weight"])
        floor = float(data["floor"])

        if supply < 0 or budget <= 0:
            raise ValueError("供給量または予算が不正です。")

        if len(demands) != 3 or len(fees) != 3:
            raise ValueError("店舗は3店舗分入力してください。")

        if any(x <= 0 for x in demands):
            raise ValueError("需要量は1以上にしてください。")

        if any(x < 0 for x in fees):
            raise ValueError("配送費は0以上にしてください。")

        if not 0 <= weight <= 100:
            raise ValueError("公平性の重みは0〜100です。")

        if not 0 <= floor <= 100:
            raise ValueError("最低充足率は0〜100です。")

        result = optimize(
            supply,
            budget,
            demands,
            fees,
            weight,
            floor
        )

        if result is None:
            return jsonify({"success": False})

        return jsonify({
            "success": True,
            "result": result
        })

    except (ValueError, TypeError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


@app.route("/compare", methods=["POST"])
def compare():

    try:
        data = request.get_json()

        supply = int(data["supply"])
        budget = int(data["budget"])
        demands = [int(x) for x in data["demands"]]
        fees = [int(x) for x in data["fees"]]
        floor = float(data["floor"])

        if supply < 0 or budget <= 0:
            raise ValueError("供給量または予算が不正です。")

        if len(demands) != 3 or len(fees) != 3:
            raise ValueError("店舗は3店舗分必要です。")

        if any(x <= 0 for x in demands):
            raise ValueError("需要量は1以上にしてください。")

        if any(x < 0 for x in fees):
            raise ValueError("配送費は0以上にしてください。")

        if not 0 <= floor <= 100:
            raise ValueError("最低充足率は0〜100です。")

        results = []

        for weight in [0, 25, 50, 75, 100]:

            result = optimize(
                supply,
                budget,
                demands,
                fees,
                weight,
                floor
            )

            if result is None:
                results.append({
                    "weight": weight,
                    "feasible": False
                })

            else:
                result["weight"] = weight
                result["feasible"] = True
                results.append(result)

        return jsonify({
            "success": True,
            "results": results
        })

    except (ValueError, TypeError, KeyError) as e:
        return jsonify({"error": str(e)}), 400


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
