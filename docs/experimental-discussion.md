# Results and Discussion

## Article-ready English text

The available evidence provides functional, rather than exhaustive statistical, validation of YachayRepo. Under normal operation (E1), all three RF1 and all three RF3 pilot retrievals completed with HTTP 200 responses and matching size and SHA-256. Mean download latency was 25.10 ms for RF1 and 17.50 ms for RF3. However, the sample size was only three observations per configuration, and the experiments ran on a single Docker host. Consequently, the observed difference must not be interpreted as evidence that RF3 improves normal-operation latency.

During the controlled single-node failure (E2), RF3 completed all three retrievals, with a mean latency of 15.52 ms and a 100% successful request rate. Failure detection required 3.12 s in the pilot, with 250 ms observation uncertainty. An earlier end-to-end monitor validation reported approximately 3.02 s. Both values are consistent with three failed health checks, although they are individual observations rather than a detection-time distribution. For RF1, loss of the sole replica host implies zero availability by construction; this is a theoretical conditional result and was not measured.

Automatic recovery (E3) restored three accessible RF3 replicas on distinct hosts 15.96 s after the stop command and 13.09 s after the node was classified as DOWN. The logged replica transfer itself required 71.8 ms, showing that detection, the configured grace period, scheduling, and observation dominated the end-to-end recovery interval. Historical validations reported 5.13 s for a secondary replacement, 4.53 s for an origin replacement, 0.47 s for a confirmed missing replica, and 0.39 s for a corrupted replica. These values describe different recovery paths and were therefore not pooled.

Multiple-node failure behavior (E4) was not executed. Under the documented physical-antiaffinity model, RF3 places copies on three distinct hosts and can retain a readable source after one or two of those hosts fail. Failure of all three replica hosts leaves no integral source and makes automatic reconstruction impossible. RF1 loses availability when its only replica host fails. This model assumes that the coordinator and PostgreSQL remain available; both are single points of failure outside the storage-node comparison.

The replication comparison (E5) exposes the expected availability-cost trade-off. RF1 produced 0% content-storage overhead, whereas RF3 produced 200%, corresponding to three stored bytes for every original byte. For the 94,986,240-byte dataset, the theoretical content footprint is 94,986,240 bytes under RF1 and 284,958,720 bytes under RF3. Filesystem allocation, Docker-layer usage, and catalog overhead were not measured. In return for this cost, the pilot demonstrated successful RF3 failover and restoration from an accessible integral source.

Overall, the results support the correctness of integrity checking, physical antiaffinity, read failover, health detection, and replica repair. They do not establish production-scale latency, availability, or statistical superiority. The infrastructure is an academic WiFi deployment with six logical nodes distributed across four storage hosts, deterministic placement without utilization-aware balancing, and central coordinator and PostgreSQL dependencies.

## IEEE-compatible LaTeX

```latex
\section{Results and Discussion}
The available evidence provides functional rather than exhaustive statistical
validation of YachayRepo. Under normal operation (E1), all RF1 and RF3 pilot
retrievals completed with valid size and SHA-256. Mean download latency was
25.10~ms for RF1 and 17.50~ms for RF3 ($n=3$ per configuration). Because the
sample was small and executed on one Docker host, this difference does not
demonstrate a latency advantage for RF3.

During a single-node failure (E2), RF3 completed 3/3 retrievals with a mean
latency of 15.52~ms and a 100\% successful request rate. Detection required
3.12~s with 250~ms observation uncertainty; a previous validation observed
approximately 3.02~s. The conditional RF1 result---zero availability when its
sole replica host is unavailable---is theoretical and was not measured.

For automatic recovery (E3), three accessible replicas on distinct hosts were
restored 15.96~s after the stop command and 13.09~s after DOWN. The logged data
transfer required only 71.8~ms, indicating that detection, grace, scheduling,
and observation dominated recovery. Historical recovery paths ranged from
0.39~s to 5.13~s but were not pooled because they represented different fault
types.

Multiple-node failures (E4) were not executed. The antiaffinity model predicts
that RF3 retains a source after one or two replica-host failures and loses all
sources after three; RF1 loses its source after one. This assumes that the
coordinator and PostgreSQL remain operational.

Finally, RF1 and RF3 incurred 0\% and 200\% content-storage overhead,
respectively (E5). For the 94,986,240-byte dataset, this corresponds to
94,986,240 and 284,958,720 bytes. Filesystem and catalog allocation were not
measured. Thus, RF3 trades a threefold content footprint for the failover and
repair capability observed in the pilot.
```

Use the generated LaTeX tables from `experiments/results/` and the PDF figures from `experiments/plots/`. Captions must retain the evidence labels, especially for the historical proxy and theoretical E4 model.
