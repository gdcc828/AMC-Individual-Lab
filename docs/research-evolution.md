# Research evolution

## From platform comparisons to a controlled troubleshooting task

Earlier Unified work established reusable fault fixtures, diagnostic restrictions and checks for changes in lab state. A comparison of IOL and IOSv informed the decision to hold the platform constant on IOL. This reduced one source of variation while preserving three different diagnostic problems.

Changes in the institutional model catalogue made deployment qualification part of the design. Final3 replaced an earlier campaign with three qualified deployments, a common prompt and randomized order within topology blocks. The controller separated operational acceptance from the quality of the final diagnosis. This allowed the [reliability analysis](../workstream-a/results/reliability.md) to account for interruptions without treating every failed attempt as a diagnostic miss.

The [HOST-BR investigation](../workstream-a/methodology/README.md) illustrates the limit of retrospective evidence. Later recovery could establish readiness for another attempt, but could not fill in missing contemporaneous postflight observations. Three positions stayed unfilled. Final3 scoring closed on 21 December 2026.

## From live observation to common recorded evidence

The VoIP lab supplied bounded call and traffic controls. The [monitoring architecture](../monitoring/README.md) separated those controls from router, PBX and media measurements. Receiver timing and native UDP interval accounting became important because a longer receive interval can lower average throughput even when all datagrams arrive.

The formal [RC1 acquisition](../workstream-b/methodology/acquisition.md) preserved one record for each of three competing loads. Giving all four deployments identical records removed variation in the evidence available to each deployment within a scenario. It also changed the question from choosing tests to interpreting observations.

The final evaluation used institutional defaults and excluded the earlier client-capped evaluation. It closed on 22 December 2026. The [27 December demonstration](../demonstration/README.md) subsequently illustrated the monitoring system under one load. It supplied no additional observations to the study.

The chronology is recorded in `methodology.research_evolution` in the [Explorer data](../explorer/dataset.json). Earlier campaigns and qualification attempts contribute no scores to either final population.
