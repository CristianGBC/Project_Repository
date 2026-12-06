from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import statistics


T_CRITICAL_95 = {2: 4.3026527297, 19: 2.0930240544}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader(); writer.writerows(rows)


def stats(values: list[float]) -> dict[str, float | int]:
    ordered = sorted(values)
    n = len(values)
    mean = statistics.fmean(values)
    sd = statistics.stdev(values) if n > 1 else 0.0
    p95_index = max(0, math.ceil(0.95 * n) - 1)
    t_value = T_CRITICAL_95.get(n - 1, 1.96)
    half = t_value * sd / math.sqrt(n) if n > 1 else 0.0
    return {
        "n": n, "mean": mean, "median": statistics.median(values), "stddev": sd,
        "minimum": ordered[0], "maximum": ordered[-1], "p95": ordered[p95_index],
        "ci95_low": mean - half, "ci95_high": mean + half,
    }


def fmt(value: object) -> str:
    return f"{value:.6f}" if isinstance(value, float) else str(value)


def latex_escape(value: object) -> str:
    return str(value).replace("_", r"\_").replace("%", r"\%")


def write_latex(path: Path, rows: list[dict], columns: list[str], caption: str, label: str) -> None:
    lines = [
        r"\begin{table}[t]", r"\centering", r"\caption{" + caption + "}",
        r"\label{" + label + "}", r"\resizebox{\columnwidth}{!}{%",
        r"\begin{tabular}{" + "l" * len(columns) + "}", r"\hline",
        " & ".join(latex_escape(column) for column in columns) + r" \\", r"\hline",
    ]
    for row in rows:
        lines.append(" & ".join(latex_escape(row[column]) for column in columns) + r" \\")
    lines.extend([r"\hline", r"\end{tabular}%", r"}", r"\end{table}", ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def save_figure(fig, plots: Path, name: str) -> None:
    fig.tight_layout()
    fig.savefig(plots / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(plots / f"{name}.pdf", bbox_inches="tight")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("experiments/results"))
    parser.add_argument("--plots", type=Path, default=Path("experiments/plots"))
    parser.add_argument("--historical", type=Path, default=Path("experiments/json-interchange/experiments/results"))
    args = parser.parse_args(); args.results.mkdir(parents=True, exist_ok=True); args.plots.mkdir(parents=True, exist_ok=True)

    retrieval_sets = {
        ("E1", "M1", "RF1 normal"): args.results / "pilot-rf1-retrieval.csv",
        ("E1", "M1", "RF3 normal"): args.results / "pilot-rf3-retrieval.csv",
        ("E2", "M1", "RF3 single-node failure"): args.results / "pilot-rf3-failover-retrieval.csv",
    }
    metric_rows = []
    raw_rows = []
    for (scenario, metric, condition), path in retrieval_sets.items():
        rows = read_csv(path)
        values = [float(row["download_latency_ms"]) for row in rows if row["success"].lower() == "true"]
        summary = stats(values)
        metric_rows.append({"scenario": scenario, "metric": metric, "condition": condition,
                            "evidence_type": "observed_pilot", "unit": "ms", **{k: fmt(v) for k, v in summary.items()},
                            "source": path.name, "limitation": "n=3; single-host Docker pilot"})
        for row in rows:
            raw_rows.append({"scenario": scenario, "metric": metric, "condition": condition,
                             "evidence_type": "observed_pilot", "value": row["download_latency_ms"],
                             "unit": "ms", "success": row["success"], "source": path.name})

    detection = read_csv(args.results / "pilot-failure-detection.csv")[0]
    recovery = read_csv(args.results / "pilot-replica-recovery.csv")[-1]
    single_rows = [
        {"scenario": "E2", "metric": "M2", "condition": "Pilot node-bio failure", "evidence_type": "observed_pilot",
         "value": detection["detection_ms"], "unit": "ms", "source": "pilot-failure-detection.csv", "uncertainty": "250 ms polling"},
        {"scenario": "E3", "metric": "M3", "condition": "Pilot failure to accessible RF3", "evidence_type": "observed_pilot",
         "value": recovery["failure_to_rf_ms"], "unit": "ms", "source": "pilot-replica-recovery.csv", "uncertainty": "250 ms polling"},
        {"scenario": "E3", "metric": "M3", "condition": "Pilot DOWN to accessible RF3", "evidence_type": "observed_pilot",
         "value": recovery["down_to_rf_ms"], "unit": "ms", "source": "pilot-replica-recovery.csv", "uncertainty": "250 ms polling"},
        {"scenario": "E2", "metric": "M2", "condition": "Historical monitor node-math", "evidence_type": "observed_historical",
         "value": "3019", "unit": "ms", "source": "docs/health-monitoring.md", "uncertainty": "approximately; 1 s cycle"},
        {"scenario": "E3", "metric": "M3", "condition": "Historical secondary repair", "evidence_type": "observed_historical",
         "value": "5130", "unit": "ms", "source": "docs/replica-repair.md", "uncertainty": "timestamps rounded to 10 ms"},
        {"scenario": "E3", "metric": "M3", "condition": "Historical origin repair", "evidence_type": "observed_historical",
         "value": "4530", "unit": "ms", "source": "docs/replica-repair.md", "uncertainty": "timestamps rounded to 10 ms"},
        {"scenario": "E3", "metric": "M3", "condition": "Historical missing replica repair", "evidence_type": "observed_historical",
         "value": "470", "unit": "ms", "source": "docs/replica-repair.md", "uncertainty": "approximately"},
        {"scenario": "E3", "metric": "M3", "condition": "Historical corrupted replica repair", "evidence_type": "observed_historical",
         "value": "390", "unit": "ms", "source": "docs/replica-repair.md", "uncertainty": "approximately"},
    ]
    write_csv(args.results / "E1-E5_M1-M5_observations.csv", raw_rows + [
        {"scenario": x["scenario"], "metric": x["metric"], "condition": x["condition"],
         "evidence_type": x["evidence_type"], "value": x["value"], "unit": x["unit"],
         "success": "", "source": x["source"]} for x in single_rows
    ])
    write_csv(args.results / "E2_M2_failure_detection.csv", [x for x in single_rows if x["metric"] == "M2"])
    write_csv(args.results / "E3_M3_replica_recovery.csv", [x for x in single_rows if x["metric"] == "M3"])

    success_rows = [
        {"scenario": "E1", "metric": "M4", "condition": "RF1 normal", "rf": 1, "evidence_type": "observed_pilot", "requests": 3, "successful": 3, "rate_percent": 100.0, "source": "pilot-rf1-retrieval.csv"},
        {"scenario": "E1", "metric": "M4", "condition": "RF3 normal", "rf": 3, "evidence_type": "observed_pilot", "requests": 3, "successful": 3, "rate_percent": 100.0, "source": "pilot-rf3-retrieval.csv"},
        {"scenario": "E2", "metric": "M4", "condition": "RF3 single-node failure", "rf": 3, "evidence_type": "observed_pilot", "requests": 3, "successful": 3, "rate_percent": 100.0, "source": "pilot-rf3-failover-retrieval.csv"},
        {"scenario": "E2", "metric": "M4", "condition": "RF1 sole replica unavailable", "rf": 1, "evidence_type": "theoretical", "requests": "", "successful": "", "rate_percent": 0.0, "source": "RF definition; conditional prediction"},
    ]
    overhead_rows = [
        {"scenario": "E5", "metric": "M5", "rf": 1, "evidence_type": "observed_pilot", "original_bytes": 102400, "replicated_bytes": 102400, "overhead_percent": 0.0, "source": "pilot-rf1-overhead.csv"},
        {"scenario": "E5", "metric": "M5", "rf": 3, "evidence_type": "observed_pilot", "original_bytes": 102400, "replicated_bytes": 307200, "overhead_percent": 200.0, "source": "pilot-rf3-storage-overhead.csv"},
        {"scenario": "E5", "metric": "M5", "rf": 1, "evidence_type": "theoretical", "original_bytes": 94986240, "replicated_bytes": 94986240, "overhead_percent": 0.0, "source": "SO=((RF*S)-S)/S"},
        {"scenario": "E5", "metric": "M5", "rf": 3, "evidence_type": "theoretical", "original_bytes": 94986240, "replicated_bytes": 284958720, "overhead_percent": 200.0, "source": "SO=((RF*S)-S)/S"},
    ]
    tolerance_rows = []
    for failed_hosts in range(4):
        for rf in (1, 3):
            available = 100.0 if failed_hosts < rf else 0.0
            tolerance_rows.append({"scenario": "E4", "metric": "M4", "rf": rf, "failed_replica_hosts": failed_hosts,
                                   "availability_percent": available, "evidence_type": "theoretical",
                                   "assumption": "one replica per distinct failed host; coordinator and PostgreSQL available"})
    write_csv(args.results / "E1-E2_M4_successful_request_rate.csv", success_rows)
    write_csv(args.results / "E5_M5_storage_overhead.csv", overhead_rows)
    write_csv(args.results / "E4_fault_tolerance_theoretical.csv", tolerance_rows)

    legacy_rows = []
    for path in sorted(args.historical.glob("results_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for mode, label in (("with_json_schema", "With JSON Schema"), ("without_predefined_schema", "Without predefined schema")):
            latency = data[mode]["latency_ms"]
            half = T_CRITICAL_95[19] * latency["standard_deviation"] / math.sqrt(data["repetitions"])
            legacy_rows.append({"scenario": "E1", "metric": "M1", "size_bytes": data["original_file_bytes"], "mode": label,
                                "n": data["repetitions"], "mean_ms": fmt(latency["mean"]), "stddev_ms": fmt(latency["standard_deviation"]),
                                "minimum_ms": fmt(latency["minimum"]), "maximum_ms": fmt(latency["maximum"]),
                                "ci95_low_ms": fmt(latency["mean"] - half), "ci95_high_ms": fmt(latency["mean"] + half),
                                "evidence_type": "observed_historical_proxy", "source": path.name})
    write_csv(args.results / "E1_M1_historical_size_proxy.csv", legacy_rows)
    write_csv(args.results / "E1-E5_metric_summary.csv", metric_rows)

    scenario_rows = [
        {"scenario": "E1", "status": "observed_pilot", "evidence": "RF1/RF3, 3 successful downloads each; 100 KiB", "conclusion": "Normal retrieval succeeded; sample is descriptive only"},
        {"scenario": "E2", "status": "partially_observed", "evidence": "RF3 3/3 during one node failure; detection pilot and historical", "conclusion": "RF3 failover worked; RF1 failure outcome remains theoretical"},
        {"scenario": "E3", "status": "observed_pilot_and_historical", "evidence": "Accessible RF restored plus four historical repair timings", "conclusion": "Automatic repair restored RF when an integral source and host existed"},
        {"scenario": "E4", "status": "theoretical_only", "evidence": "Antiaffinity model across three replica hosts", "conclusion": "RF3 tolerates at most two failed replica hosts; not experimentally tested"},
        {"scenario": "E5", "status": "partially_observed", "evidence": "Pilot latency/SR and observed/theoretical storage overhead", "conclusion": "RF3 added 200% content bytes; no latency superiority claim is justified"},
    ]
    write_csv(args.results / "E1-E5_scenario_summary.csv", scenario_rows)

    write_latex(args.results / "table_metric_summary.tex", metric_rows,
                ["scenario", "metric", "condition", "n", "mean", "median", "p95", "evidence_type"],
                "Observed retrieval latency summary (ms).", "tab:retrieval-summary")
    write_latex(args.results / "table_scenario_summary.tex", scenario_rows,
                ["scenario", "status", "evidence", "conclusion"], "Experimental scenario evidence.", "tab:scenario-evidence")
    write_latex(args.results / "table_storage_overhead.tex", overhead_rows,
                ["scenario", "rf", "evidence_type", "original_bytes", "replicated_bytes", "overhead_percent"],
                "Storage overhead evidence and theoretical values.", "tab:storage-overhead")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.style.use("seaborn-v0_8-whitegrid")
    colors = {"observed": "#1f77b4", "historical": "#ff7f0e", "theoretical": "#7f7f7f"}

    proxy = [r for r in legacy_rows if r["mode"] == "With JSON Schema"]
    proxy.sort(key=lambda r: r["size_bytes"])
    fig, ax = plt.subplots(figsize=(6.8, 4.2)); ax.plot([r["size_bytes"]/1024 for r in proxy], [float(r["mean_ms"]) for r in proxy], marker="o", color=colors["historical"])
    ax.set(xscale="log", xlabel="Document size (KiB, log scale)", ylabel="Mean latency (ms)", title="Retrieval Latency by Document Size"); ax.text(.02,.95,"Historical JSON-transfer proxy; not current RF retrieval",transform=ax.transAxes,va="top",fontsize=8); save_figure(fig,args.plots,"E1_M1_retrieval_latency_by_size"); plt.close(fig)

    comp = metric_rows[:2]; fig, ax = plt.subplots(figsize=(6.2,4.2)); ax.bar([r["condition"] for r in comp],[float(r["mean"]) for r in comp],color=colors["observed"]); ax.set(ylabel="Mean download latency (ms)",title="RF1 vs RF3 Retrieval Latency (Pilot)"); ax.text(.02,.95,"Observed pilot, n=3 per RF, 100 KiB",transform=ax.transAxes,va="top",fontsize=8); save_figure(fig,args.plots,"E5_M1_rf1_vs_rf3_latency"); plt.close(fig)

    det=[x for x in single_rows if x["metric"]=="M2"]; fig,ax=plt.subplots(figsize=(6.8,4.2)); ax.bar(["Pilot Bio","Historical Math"],[float(x["value"])/1000 for x in det],color=[colors["observed"],colors["historical"]]); ax.set(ylabel="Detection time (s)",title="Failure Detection Time"); save_figure(fig,args.plots,"E2_M2_failure_detection_time"); plt.close(fig)

    rec=[x for x in single_rows if x["metric"]=="M3"]; labels=["Pilot total","Pilot after DOWN","Secondary","Origin","Missing","Corrupt"]; fig,ax=plt.subplots(figsize=(7.2,4.2)); ax.bar(labels,[float(x["value"])/1000 for x in rec],color=[colors["observed"]]*2+[colors["historical"]]*4); ax.set(ylabel="Recovery time (s)",title="Replica Recovery Time"); ax.tick_params(axis="x",rotation=25); save_figure(fig,args.plots,"E3_M3_replica_recovery_time"); plt.close(fig)

    fig,ax=plt.subplots(figsize=(7,4.2)); bars=ax.bar([r["condition"] for r in success_rows],[r["rate_percent"] for r in success_rows],color=[colors["observed"]]*3+[colors["theoretical"]],edgecolor="black"); bars[-1].set_hatch("//"); ax.annotate("0% (theoretical)",xy=(3,0),xytext=(3,8),ha="center",arrowprops={"arrowstyle":"->"},fontsize=8); ax.set(ylabel="Successful request rate (%)",title="Successful Request Rate under Failures",ylim=(0,110)); ax.tick_params(axis="x",rotation=20); save_figure(fig,args.plots,"E2_M4_successful_request_rate"); plt.close(fig)

    fig,ax=plt.subplots(figsize=(6.2,4.2)); observed=[r for r in overhead_rows if r["evidence_type"]=="observed_pilot"]; ax.bar([f"RF{r['rf']}" for r in observed],[r["overhead_percent"] for r in observed],color=colors["observed"]); ax.set(ylabel="Content storage overhead (%)",title="Storage Overhead Comparison"); ax.text(.02,.95,"Observed pilot equals theoretical RF content overhead; filesystem excluded",transform=ax.transAxes,va="top",fontsize=8); save_figure(fig,args.plots,"E5_M5_storage_overhead"); plt.close(fig)

    fig,ax=plt.subplots(figsize=(7,4.2)); modes=sorted({r["mode"] for r in legacy_rows});
    for mode in modes:
        rows=sorted([r for r in legacy_rows if r["mode"]==mode],key=lambda r:r["size_bytes"]); ax.plot([r["size_bytes"]/1024 for r in rows],[float(r["mean_ms"]) for r in rows],marker="o",label=mode)
    ax.set(xscale="log",xlabel="Payload size (KiB, log scale)",ylabel="Mean latency (ms)",title="Storage Node Communication Latency (Historical Proxy)"); ax.legend(); save_figure(fig,args.plots,"E1_storage_node_communication_latency"); plt.close(fig)

    fig,ax=plt.subplots(figsize=(6.8,4.2));
    for rf in (1,3):
        rows=[r for r in tolerance_rows if r["rf"]==rf]; ax.step([r["failed_replica_hosts"] for r in rows],[r["availability_percent"] for r in rows],where="post",marker="o",label=f"RF{rf}")
    ax.set(xlabel="Unavailable replica hosts",ylabel="Theoretical availability (%)",title="Fault Tolerance Comparison",xticks=[0,1,2,3],ylim=(-5,105)); ax.legend(); ax.text(.02,.05,"Theoretical; coordinator and PostgreSQL remain available",transform=ax.transAxes,fontsize=8); save_figure(fig,args.plots,"E4_fault_tolerance_comparison"); plt.close(fig)

    print(f"results={args.results} plots={args.plots} figures=8 formats=png,pdf")


if __name__ == "__main__":
    main()
