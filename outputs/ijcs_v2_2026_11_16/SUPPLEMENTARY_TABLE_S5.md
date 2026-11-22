# Supplementary Table S5. Response-prediction benchmark on the original learner split and on five further learner splits

All six models are reported for every split; no result is omitted. Splits A–E were drawn by the procedure of the original split (learner identifiers sorted, shuffled with a seeded generator, cut 70/15/15) with split seeds 20260819–20260823 in this order; the original split uses seed 20260818. Each test set has 625 learners; 98, 85, 94, 85 and 90 test learners of splits A–E also belong to the original test set. The classical models were refitted with the frozen configuration. DKT and AKT were retrained on the GPU with training seed 20260818. Each model was scored once per split. Rows for the original split repeat the values reported in Section 4.4.1 (Table VI of the manuscript; its DKT row is the CPU-trained run) and are not included in the summary. Pooled metrics weight every scored interaction equally. Mean learner AUC is the unweighted mean over test learners with both outcome classes (529 of 625 in the original split; 543, 536, 530, 523 and 527 in splits A–E); macro skill RMSE is the unweighted mean over skills. The check is post hoc and descriptive: the splits reuse the same 4,163 learners and are not independent replications, and no interval or significance test was computed.

## Per-split results

| Split | Model | Test interactions | AUC | Log loss | Brier | RMSE | Accuracy | Mean learner AUC | Macro skill RMSE |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | Global prior | 47,921 | 0.500000 | 0.654983 | 0.231151 | 0.480782 | 0.637862 | 0.500000 | 0.489260 |
| Original | Skill prior | 47,921 | 0.621357 | 0.632534 | 0.220814 | 0.469908 | 0.650487 | 0.583071 | 0.453842 |
| Original | Regularized PFA | 47,921 | 0.684664 | 0.612355 | 0.210390 | 0.458683 | 0.673191 | 0.533326 | 0.451556 |
| Original | Fitted BKT | 47,921 | 0.700343 | 0.592108 | 0.202578 | 0.450087 | 0.693203 | 0.563927 | 0.455933 |
| Original | DKT | 47,921 | 0.737225 | 0.567278 | 0.192195 | 0.438400 | 0.709000 | 0.592716 | 0.435470 |
| Original | AKT | 47,921 | 0.748933 | 0.559447 | 0.188754 | 0.434458 | 0.714468 | 0.595175 | 0.416941 |
| A | Global prior | 54,811 | 0.500000 | 0.639504 | 0.223650 | 0.472917 | 0.662878 | 0.500000 | 0.472740 |
| A | Skill prior | 54,811 | 0.627266 | 0.616227 | 0.213405 | 0.461958 | 0.669665 | 0.587421 | 0.439569 |
| A | Regularized PFA | 54,811 | 0.685853 | 0.595138 | 0.201918 | 0.449353 | 0.695627 | 0.531450 | 0.436425 |
| A | Fitted BKT | 54,811 | 0.706376 | 0.573474 | 0.194251 | 0.440740 | 0.710569 | 0.568128 | 0.437529 |
| A | DKT | 54,811 | 0.741695 | 0.549272 | 0.184607 | 0.429659 | 0.726223 | 0.588982 | 0.420210 |
| A | AKT | 54,811 | 0.749933 | 0.544164 | 0.182436 | 0.427126 | 0.728668 | 0.596769 | 0.411644 |
| B | Global prior | 57,972 | 0.500000 | 0.647347 | 0.227451 | 0.476918 | 0.650193 | 0.500000 | 0.483566 |
| B | Skill prior | 57,972 | 0.626798 | 0.623346 | 0.216625 | 0.465430 | 0.660923 | 0.587830 | 0.458597 |
| B | Regularized PFA | 57,972 | 0.687948 | 0.599373 | 0.205074 | 0.452850 | 0.685521 | 0.521105 | 0.453128 |
| B | Fitted BKT | 57,972 | 0.700374 | 0.584512 | 0.199145 | 0.446257 | 0.699821 | 0.560439 | 0.452064 |
| B | DKT | 57,972 | 0.743248 | 0.557980 | 0.187707 | 0.433251 | 0.720675 | 0.596588 | 0.434139 |
| B | AKT | 57,972 | 0.745028 | 0.554986 | 0.186795 | 0.432198 | 0.722262 | 0.581853 | 0.435111 |
| C | Global prior | 53,079 | 0.500000 | 0.635296 | 0.221617 | 0.470763 | 0.669304 | 0.500000 | 0.474487 |
| C | Skill prior | 53,079 | 0.621020 | 0.614144 | 0.212334 | 0.460797 | 0.673562 | 0.580351 | 0.444396 |
| C | Regularized PFA | 53,079 | 0.687380 | 0.588099 | 0.199922 | 0.447127 | 0.698261 | 0.532091 | 0.439608 |
| C | Fitted BKT | 53,079 | 0.699338 | 0.574351 | 0.194363 | 0.440866 | 0.714313 | 0.559594 | 0.444152 |
| C | DKT | 53,079 | 0.747131 | 0.543684 | 0.181931 | 0.426534 | 0.731928 | 0.595075 | 0.424339 |
| C | AKT | 53,079 | 0.752484 | 0.539042 | 0.180082 | 0.424360 | 0.734603 | 0.592590 | 0.419331 |
| D | Global prior | 47,190 | 0.500000 | 0.654532 | 0.230922 | 0.480543 | 0.639161 | 0.500000 | 0.483879 |
| D | Skill prior | 47,190 | 0.634297 | 0.628712 | 0.219164 | 0.468149 | 0.648887 | 0.582753 | 0.447946 |
| D | Regularized PFA | 47,190 | 0.704731 | 0.598024 | 0.203238 | 0.450820 | 0.685230 | 0.525830 | 0.442802 |
| D | Fitted BKT | 47,190 | 0.717954 | 0.577966 | 0.196265 | 0.443018 | 0.704853 | 0.564889 | 0.450509 |
| D | DKT | 47,190 | 0.747389 | 0.555399 | 0.187070 | 0.432515 | 0.721170 | 0.577349 | 0.422871 |
| D | AKT | 47,190 | 0.758439 | 0.546802 | 0.183684 | 0.428584 | 0.725514 | 0.593158 | 0.417686 |
| E | Global prior | 41,369 | 0.500000 | 0.664553 | 0.235751 | 0.485541 | 0.624332 | 0.500000 | 0.482140 |
| E | Skill prior | 41,369 | 0.628534 | 0.638473 | 0.223866 | 0.473145 | 0.638062 | 0.593553 | 0.448106 |
| E | Regularized PFA | 41,369 | 0.695652 | 0.609874 | 0.209909 | 0.458158 | 0.666610 | 0.532052 | 0.440609 |
| E | Fitted BKT | 41,369 | 0.714302 | 0.589681 | 0.201404 | 0.448780 | 0.695086 | 0.567554 | 0.441339 |
| E | DKT | 41,369 | 0.749583 | 0.562274 | 0.190141 | 0.436051 | 0.711015 | 0.607612 | 0.428181 |
| E | AKT | 41,369 | 0.759171 | 0.554972 | 0.187236 | 0.432708 | 0.719452 | 0.596463 | 0.418130 |

## Summary over the five further splits (A–E)

SD is the sample standard deviation over the five splits. The original split is not included.

| Model | Statistic | AUC | Log loss | Brier | RMSE | Accuracy | Mean learner AUC | Macro skill RMSE |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Global prior | Mean | 0.500000 | 0.648246 | 0.227878 | 0.477336 | 0.649174 | 0.500000 | 0.479362 |
| Global prior | SD | 0.000000 | 0.011730 | 0.005668 | 0.005927 | 0.018107 | 0.000000 | 0.005325 |
| Global prior | Minimum | 0.500000 | 0.635296 | 0.221617 | 0.470763 | 0.624332 | 0.500000 | 0.472740 |
| Global prior | Maximum | 0.500000 | 0.664553 | 0.235751 | 0.485541 | 0.669304 | 0.500000 | 0.483879 |
| Skill prior | Mean | 0.627583 | 0.624180 | 0.217079 | 0.465896 | 0.658220 | 0.586382 | 0.447723 |
| Skill prior | SD | 0.004738 | 0.009868 | 0.004654 | 0.004984 | 0.014723 | 0.005103 | 0.007000 |
| Skill prior | Minimum | 0.621020 | 0.614144 | 0.212334 | 0.460797 | 0.638062 | 0.580351 | 0.439569 |
| Skill prior | Maximum | 0.634297 | 0.638473 | 0.223866 | 0.473145 | 0.673562 | 0.593553 | 0.458597 |
| Regularized PFA | Mean | 0.692313 | 0.598101 | 0.204012 | 0.451662 | 0.686250 | 0.528506 | 0.442514 |
| Regularized PFA | SD | 0.007913 | 0.007891 | 0.003795 | 0.004190 | 0.012445 | 0.004900 | 0.006362 |
| Regularized PFA | Minimum | 0.685853 | 0.588099 | 0.199922 | 0.447127 | 0.666610 | 0.521105 | 0.436425 |
| Regularized PFA | Maximum | 0.704731 | 0.609874 | 0.209909 | 0.458158 | 0.698261 | 0.532091 | 0.453128 |
| Fitted BKT | Mean | 0.707669 | 0.579997 | 0.197086 | 0.443932 | 0.704928 | 0.564121 | 0.445119 |
| Fitted BKT | SD | 0.008277 | 0.006941 | 0.003123 | 0.003512 | 0.007792 | 0.003952 | 0.006126 |
| Fitted BKT | Minimum | 0.699338 | 0.573474 | 0.194251 | 0.440740 | 0.695086 | 0.559594 | 0.437529 |
| Fitted BKT | Maximum | 0.717954 | 0.589681 | 0.201404 | 0.448780 | 0.714313 | 0.568128 | 0.452064 |
| DKT | Mean | 0.745809 | 0.553722 | 0.186291 | 0.431602 | 0.722202 | 0.593121 | 0.425948 |
| DKT | SD | 0.003239 | 0.007325 | 0.003134 | 0.003634 | 0.007735 | 0.011087 | 0.005410 |
| DKT | Minimum | 0.741695 | 0.543684 | 0.181931 | 0.426534 | 0.711015 | 0.577349 | 0.420210 |
| DKT | Maximum | 0.749583 | 0.562274 | 0.190141 | 0.436051 | 0.731928 | 0.607612 | 0.434139 |
| AKT | Mean | 0.753011 | 0.547993 | 0.184047 | 0.428995 | 0.726100 | 0.592167 | 0.420380 |
| AKT | SD | 0.005935 | 0.006961 | 0.003007 | 0.003507 | 0.005877 | 0.006066 | 0.008757 |
| AKT | Minimum | 0.745028 | 0.539042 | 0.180082 | 0.424360 | 0.719452 | 0.581853 | 0.411644 |
| AKT | Maximum | 0.759171 | 0.554986 | 0.187236 | 0.432708 | 0.734603 | 0.596769 | 0.435111 |
