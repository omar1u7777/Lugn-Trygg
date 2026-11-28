# Verification of the proposed 20-article list (HKR DA311B mini-thesis, NN5 / missingness study)

Method note: metadata came from the OpenAlex API (`api.openalex.org/works/doi:...`), the Crossref API (`api.crossref.org/works/...`) and the Semantic Scholar API. Full texts were read from arXiv (via export.arxiv.org) for Tang 2020 (arXiv 1911.10273), Wu 2021 (arXiv 2103.02164), Pachal & Achar 2022 (arXiv 2208.08933) and Marisca 2024 (arXiv 2402.10634). This session's network blocked these hosts: dblp.org, ojs.aaai.org, proceedings.mlr.press, sciencedirect.com, ieeexplore.ieee.org, mdpi.com, dl.acm.org, ira.lib.polyu.edu.hk. So DBLP, the publisher PDFs and the paywalled or OA journal full texts for Abed 2026, Bin Yousuf 2026, Zhang 2024, Meng 2026 and Hussain 2025 were **not** read. Statements about those five papers rest only on their abstracts. Citation counts are OpenAlex `cited_by_count` as of 2026-11-28 and they change daily.

## Q1. Bibliographic verification and citation counts (all 20)

### Takeaway
All 20 items exist and the core metadata (authors, venue, volume, pages) checks out. There are four small corrections. (1) Pachal & Achar's DOI is 10.1145/3511808.3557449, CIKM 2022, pp. 1605–1614. (2) Wu et al.'s DOI is 10.1609/aaai.v35i1.16145. (3) The Meng 2026 title has a subtitle: "...: An End-to-End Nonparametric Approach". (4) Abed & Alshayeji 2026 is titled "Hybrid XGBoost-LSTM model for oil well production forecasting using the Volve field dataset". It is a hybrid forecasting paper, not a missing-pattern study.

### Cited Findings
**Omar**
- Shannon, C. E. (1948). A Mathematical Theory of Communication. *Bell System Technical Journal* 27(3):379–423. DOI 10.1002/j.1538-7305.1948.tb01338.x. OpenAlex: 98,363 citations. Note that Part 2 appeared in 27(4):623–656, which this query did not check. — [OpenAlex W1995875735](https://api.openalex.org/works/W1995875735)
- Chen, T. & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *KDD '16*, pp. 785–794. DOI 10.1145/2939672.2939785. 77,049 citations. — [OpenAlex W2295598076](https://api.openalex.org/works/W2295598076)
- Abed, S. & Alshayeji, M. H. (2026). Hybrid XGBoost-LSTM model for oil well production forecasting using the Volve field dataset. *Results in Engineering* 30:110128. DOI 10.1016/j.rineng.2026.110128. 4 citations. Not retracted. — [Crossref](https://api.crossref.org/works/10.1016/j.rineng.2026.110128); [OpenAlex](https://api.openalex.org/works/doi:10.1016/j.rineng.2026.110128)
- Hussain, A., Giangrande, P., Franchini, G., Fenili, L., Messi, S. (2025). Analyzing the Effect of Error Estimation on Random Missing Data Patterns in Mid-Term Electrical Forecasting. *Electronics* 14(7):1383. Published 2025-03-29. DOI 10.3390/electronics14071383. 14 citations. — [Crossref](https://api.crossref.org/works/10.3390/electronics14071383)
- Tang, X., Yao, H., Sun, Y., Aggarwal, C., Mitra, P., Wang, S. (2020). Joint Modeling of Local and Global Temporal Dynamics for Multivariate Time Series Forecasting with Missing Values. *AAAI* 34(04):5956–5963. DOI 10.1609/aaai.v34i04.6056. 161 citations. — [OpenAlex W2997705255](https://api.openalex.org/works/W2997705255)

**Mattias**
- Vaswani et al. (2017). Attention Is All You Need. *NeurIPS (NIPS) 30*, pp. 5998–6008. OpenAlex holds only the arXiv DOI 10.48550/arXiv.1706.03762. 128,030 citations. — [OpenAlex W2626778328](https://api.openalex.org/works/W2626778328)
- Che, Z., Purushotham, S., Cho, K., Sontag, D., Liu, Y. (2018). Recurrent Neural Networks for Multivariate Time Series with Missing Values. *Scientific Reports* 8:6085. DOI 10.1038/s41598-018-24271-9. 3,339 citations. — [OpenAlex W2964010366](https://api.openalex.org/works/W2964010366)
- Meng, Z., Guo, Y., Zhao, C. Probabilistic Wind Power Forecasting With Missing Data Tolerance: **An End-to-End Nonparametric Approach**. *IEEE Trans. Sustainable Energy* 17(2):1202–1213, April 2026 issue. DOI 10.1109/TSTE.2025.3611370. OpenAlex dates it 2025 because of early access. 7 citations. — [Crossref](https://api.crossref.org/works/10.1109/TSTE.2025.3611370)
- Miao, X., Wu, Y., Chen, L., Gao, Y., Yin, J. An Experimental Survey of Missing Data Imputation Algorithms. *IEEE TKDE*. DOI 10.1109/TKDE.2022.3186498. Crossref still shows the early-access record (2022, pp. 1–20). Semantic Scholar gives vol. 35, pp. 6630–6650, 2023. Issue no. 7 was **not confirmed** by any source reached. OpenAlex: 182 citations; Semantic Scholar: 153. An ICDE 2024 extended abstract with the same title exists (DOI 10.1109/ICDE60146.2024.00500); do not confuse the two. — [Crossref](https://api.crossref.org/works/10.1109/TKDE.2022.3186498); [Semantic Scholar](https://api.semanticscholar.org/graph/v1/paper/DOI:10.1109/TKDE.2022.3186498?fields=title,venue,year,journal,citationCount)
- Zhang, H., Li, B., Su, S.-F., Yang, W., Xie, L. (2024). A Novel Hybrid Transformer-Based Framework for Solar Irradiance Forecasting Under Incomplete Data Scenarios. *IEEE TII* 20(6):8605–8615. DOI 10.1109/TII.2024.3369671. 54 citations. — [Crossref](https://api.crossref.org/works/10.1109/TII.2024.3369671)

**Suha**
- Hochreiter, S. & Schmidhuber, J. (1997). Long Short-Term Memory. *Neural Computation* 9(8):1735–1780. DOI 10.1162/neco.1997.9.8.1735. 135,561 citations. — [OpenAlex W2064675550](https://api.openalex.org/works/W2064675550)
- Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R. J., Wasserman, L. (2018). Distribution-Free Predictive Inference for Regression. *JASA* 113(523):1094–1111. DOI 10.1080/01621459.2017.1307116. 2,258 citations. — [OpenAlex W2964060211](https://api.openalex.org/works/W2964060211)
- Pachal, S. & Achar, A. (2022). Sequence Prediction under Missing Data: An RNN Approach without Imputation. *CIKM '22*, pp. 1605–1614. **DOI 10.1145/3511808.3557449**. 9 citations. — [OpenAlex W4306317258](https://api.openalex.org/works/W4306317258)
- Tawakuli, A., Kaiser, D., Engel, T. (2023). Experience: Differentiating Between Isolated and Sequence Missing Data. *ACM JDIQ* 15(2), article pp. 1–15. DOI 10.1145/3575809. 7 citations. — [OpenAlex](https://api.openalex.org/works/doi:10.1145/3575809)
- Yu, C., Wang, F., Shao, Z., Qian, T., Zhang, Z., et al. (2024). GinAR: An End-To-End Multivariate Time Series Forecasting Model Suitable for Variable Missing. *KDD '24*, pp. 3989–4000. DOI 10.1145/3637528.3672055. 86 citations. — [OpenAlex W4401857089](https://api.openalex.org/works/W4401857089)

**Daahir**
- Bahdanau, D., Cho, K., Bengio, Y. Neural Machine Translation by Jointly Learning to Align and Translate. ICLR 2015 (OpenAlex indexes only the arXiv record 1409.0473, dated 2014). 27,728 citations on that record; this count is likely incomplete because of how ICLR records are indexed. — [OpenAlex search](https://api.openalex.org/works?search=Neural%20Machine%20Translation%20by%20Jointly%20Learning%20to%20Align%20and%20Translate)
- Little, R. J. A. & Rubin, D. B. (2019). *Statistical Analysis with Missing Data*, 3rd ed. Wiley. DOI 10.1002/9781119482260. OpenAlex type: **book**. 3,313 citations on the 3rd edition; the 2nd edition (2002) has 13,219. — [OpenAlex search](https://api.openalex.org/works?search=Statistical%20Analysis%20with%20Missing%20Data)
- Marisca, I., Alippi, C., Bianchi, F. M. (2024). Graph-based Forecasting with Missing Data through Spatiotemporal Downsampling. ICML 2024, PMLR 235. The arXiv comment reads "Accepted at ICML 2024". OpenAlex: 45 citations. The PMLR page numbers were **not verified** because proceedings.mlr.press and dblp were blocked. — [arXiv API](https://export.arxiv.org/api/query?id_list=2402.10634)
- Bin Yousuf, K., Akter, A., Noor, H. A., Hoque, A., Ahmed, A. (2026). A hybrid XGBoost-LSTM model with physics-informed features and uncertainty quantification for solar power forecasting. *Energy Reports* 15:109068. DOI 10.1016/j.egyr.2026.109068. 23 citations. — [OpenAlex](https://api.openalex.org/works/doi:10.1016/j.egyr.2026.109068)
- Wu, Y., Ni, J., Cheng, W., Zong, B., Song, D., Chen, Z., Liu, Y., Zhang, X., Chen, H., Davidson, S. B. (2021). Dynamic Gaussian Mixture based Deep Generative Model For Robust Forecasting on Sparse Multivariate Time Series. *AAAI* 35(1):651–659. **DOI 10.1609/aaai.v35i1.16145**. 93 citations. — [OpenAlex](https://api.openalex.org/works/doi:10.1609/aaai.v35i1.16145)

### Inferences
- Every item except Little & Rubin, which is a book, is a peer-reviewed journal article or a peer-reviewed conference paper.
- Vaswani (NeurIPS) and Bahdanau (ICLR) are peer-reviewed conference papers that have no publisher DOI. Cite them with their proceedings details and, optionally, the arXiv identifier. Being "arXiv-indexed" does not make them "preprint-only".
- For Meng 2026, use the year 2026 and vol. 17(2). For Miao, use 2023 and vol. 35 (issue 7 still unconfirmed) rather than the 2022 early-access record.

### Gaps
- The DBLP cross-check could not be done because dblp.org was blocked.
- The Miao issue number (7) and the Marisca PMLR pages were not confirmed.
- Shannon's citation should cover both parts (27(3) and 27(4)). Part 2 was not looked up here.

## Q2. Venue quality, peer review and fit to teacher rules

### Takeaway
The venues are strong: AAAI, KDD, ICML, CIKM, NeurIPS, ICLR, IEEE TKDE/TII/TSTE, JASA, Sci Rep, ACM JDIQ and Neural Computation. Four items carry real risk:
- **Little & Rubin** is a book, not an article.
- **Shannon** has little topical connection to the study.
- **Abed 2026 and Hussain 2025** come from mid-tier, high-volume open-access outlets and have low citation counts.
- **Bin Yousuf 2026** is in an open-access Elsevier journal and only partly matches how it is described in the list.

### Cited Findings
- Little & Rubin (2019) is indexed as type "book" (Wiley Series in Probability and Statistics). — [OpenAlex](https://api.openalex.org/works?search=Statistical%20Analysis%20with%20Missing%20Data)
- Abed 2026 has 4 citations and Hussain 2025 has 14 (OpenAlex). Both are Elsevier/MDPI open-access journals, and both are peer-reviewed. — [OpenAlex Abed](https://api.openalex.org/works/doi:10.1016/j.rineng.2026.110128); [OpenAlex Hussain](https://api.openalex.org/works/doi:10.3390/electronics14071383)
- Tawakuli 2023 (7 citations) and Pachal 2022 (9 citations) have low counts, but their venues are ACM JDIQ and ACM CIKM. — [OpenAlex Tawakuli](https://api.openalex.org/works/doi:10.1145/3575809); [OpenAlex Pachal](https://api.openalex.org/works/W4306317258)

### Inferences
- **Timespan rule.** Items that sit outside 2020–2026 or are classics: Shannon, Hochreiter and Bahdanau (best-paper slots), plus Chen 2016, Che 2018, Lei 2018 and Little & Rubin 2019 (theory slots). This matches the "classics only as best/theory" rule. Vaswani 2017 is used as a best paper, which is also fine. The optional slots (Tang 2020, Zhang 2024, GinAR 2024, Wu 2021) all fall within 2020–2026.
- **Little & Rubin.** It is not an "article". If the teacher reads "article" strictly, swap it for Rubin (1976), "Inference and missing data", *Biometrika* 63(3):581–592. That paper is the original MCAR/MAR definition and is a peer-reviewed article. Its metadata was not verified in this session.
- **Shannon as "best paper".** It is defensible as "best paper ever", but it does nothing for the RQ. Cho et al. (2014, EMNLP), the paper that introduced the GRU, would give the same "classic" credit and also cover the GRU model. No GRU source currently appears anywhere in the list. Cho 2014 was not verified in this session.
- **Duplicate topic.** Three best-paper slots go to attention or recurrent architectures (Vaswani, Hochreiter, Bahdanau). That is reasonable, because the LSTM with temporal attention needs Bahdanau, and the LSTM needs Hochreiter. Vaswani (the Transformer) is the least necessary of the three, since no Transformer model is used.

### Gaps
- SJR/JCR quartiles were not checked, because no ranking source was reachable. Do not state quartiles without checking them.
- The teacher's exact definition of "article" is unknown. Ask the teacher.

## Q3. Content checks on the gap claims (Tang, Wu, Marisca, Abed)

### Takeaway
The gap claims about **Tang and Wu are confirmed** from the arXiv full texts.
- **Tang:** XGBoost and LR received the raw series concatenated with the mask, with no time-since-last-observation or decay feature. The robustness section explains the XGBoost/LR degradation with a mechanism it never tests. Missingness was only random point-wise.
- **Wu:** copies the same setup ("we follow (Tang et al. 2020)").
- **Marisca:** does evaluate Point vs Block missing, but with confounds (explained below).
- **Abed:** that it tests random vs block missingness for XGBoost is **unverified and unlikely**. The abstract only mentions a "missing-data sensitivity" analysis under forward-fill.

### Cited Findings
- **Tang 2020, baselines.** "Because conventional linear regression model cannot directly handle missing values, we concatenate each MTS with its mask matrix as the input features to train LR"; "XGBoost ... We use the same setting of LR to train XGBoost." GRU-D is described as combining "statistical features and linear decay in RNN". Note that Che et al. actually use an exponential decay, and Wu et al. describe it that way. — [Tang et al. arXiv 1911.10273 v1 ("Accepted by AAAI 2020"), p. 6 of the PDF](https://export.arxiv.org/abs/1911.10273)
- **Tang 2020, robustness.** "we randomly drop p% of observed values ... p from {10, 30, 50, 70, 90}"; "the forecasting error of non-RNN methods raises dramatically as p increasing, because they fail to model missing temporal patterns for the forecasting. GRU-D and BRITS explicitly handle missing values and achieve lower errors compared with LR and XGBoost." No experiment isolates the "missing temporal patterns" explanation, for example by giving XGBoost a time-since-last-observation (Δt) feature. — [Tang et al. arXiv 1911.10273, p. 6](https://export.arxiv.org/abs/1911.10273)
- **Page check.** In the arXiv v1 PDF, the baseline description and the robustness paragraph are both on page 6 of 9. The proceedings span pp. 5956–5963, so page 6 corresponds to p. 5961 **if the layout is identical**. The AAAI proceedings PDF itself could not be opened (ojs.aaai.org was blocked), so cite "p. 5961" only after checking the publisher PDF. — [arXiv](https://export.arxiv.org/abs/1911.10273); [OpenAlex pages 5956–5963](https://api.openalex.org/works/W2997705255)
- **Tang 2020, Table 1.** On Beijing Air (natural missingness), XGB at horizon k=1 scores RMSE 0.0389 / MAE 0.0229. That is better than GRU-D (0.0459 / 0.0305) and better than LGnet (0.0451 / 0.0300). So XGBoost with a mask is competitive at low or natural missingness, and the claimed weakness shows only under heavy synthetic MCAR. — [Tang et al. arXiv 1911.10273, Table 1](https://export.arxiv.org/abs/1911.10273)
- **Wu 2021.** "Among these methods, VAR, XGBoost, LSTM and DMM cannot handle missing values. Therefore, we follow (Tang et al. 2020) to concatenate each MTS with its mask matrix as their input features." Meanwhile, "GRU-D and LGNet use exponential decay based imputation". For robustness, they "randomly dropped δ (0 ≤ δ ≤ 1) fraction of the observed values ... from 0 to 0.8", which is point-wise only. XGBoost ran through the scikit-learn-style xgboost package (appendix). — [Wu et al. arXiv 2103.02164 ("accepted by AAAI 2021")](https://export.arxiv.org/abs/2103.02164)
- **XGBoost has built-in missing-value handling.** Wu's statement that XGBoost "cannot handle missing values" contradicts the sparsity-aware split finding (default directions) in Chen & Guestrin 2016. This is an extra point for the gap argument. The section number of the sparsity-aware algorithm in Chen & Guestrin was not re-read in this session. — [Wu et al. arXiv 2103.02164](https://export.arxiv.org/abs/2103.02164); [Chen & Guestrin OpenAlex](https://api.openalex.org/works/W2295598076)
- **Marisca 2024.** "In the Point setting, each observation has a constant fixed probability η of being missing. In the Block–T setting, in addition to the random point missing, we simulate sensor faults by letting sensor observations be missing for multiple consecutive steps with probability pf ... Block–ST ... propagating the fault to all k-hop neighbors". On GraphMSO the settings are Point η=0.05, Block–T η=0.05 + pf=0.01 (≈27% missing) and Block–ST (≈67% missing). The real-world datasets use the Block settings, with AQI also run in Point. — [Marisca et al. arXiv 2402.10634](https://export.arxiv.org/abs/2402.10634)
- **Abed 2026, abstract.** The paper reports "an analysis of missing-data sensitivity under forward-fill preprocessing", with results under "operational-only samples" and "calendar-time samples including shut-ins". Its baselines are naive persistence, XGBoost-only, and standalone LSTM/GRU. The abstract does not mention random vs block or MCAR. — [OpenAlex abstract](https://api.openalex.org/works/doi:10.1016/j.rineng.2026.110128)

### Inferences
- **Gap statement is supported.** "XGBoost received the mask but not time decay" is confirmed for both Tang and Wu. "Tang explains a result without testing it" is a fair reading of the robustness paragraph. Phrase it as "attributes the degradation to an inability to model missing temporal patterns, without an ablation that supplies such information to XGBoost".
- **Marisca supports SQ1** (point vs block changes difficulty), but the comparison is confounded:
  - the missing rate differs between settings;
  - Block–T is stacked on top of point missingness;
  - the models are multivariate graph models, not univariate.
  Your design (point vs 7-day blocks at a matched 30%) fixes exactly this confound, which is worth stating.
- **Abed should not be cited for random vs block.** Forward-fill is the same as LOCF, so the paper can at most be cited for "LOCF is a common default for XGBoost/LSTM pipelines". Consider replacing it.

### Gaps
- The Abed full text was not read (ScienceDirect blocked; OpenAlex has no full text), so its exact missingness protocol is unverified.
- The proceedings page mapping for Tang p. 5961 is unverified (see above).

## Q4. Do Zhang 2024, Meng 2026, Bin Yousuf 2026, Hussain 2025 and the other items treat missing data as claimed? Relevance to RQ/SQ1/SQ2

### Takeaway
- **Strong relevance:** Che 2018, Tang 2020, Wu 2021, Pachal 2022, Tawakuli 2023, Marisca 2024 and Lei 2018.
- **Moderate:** Hussain 2025, Miao 2023, Meng 2026, Bin Yousuf 2026 and Chen & Guestrin 2016.
- **Weak:** Zhang 2024, GinAR 2024, Abed 2026 and Shannon 1948.
- **Imputation-based papers.** Zhang, Meng and Bin Yousuf all *impute* rather than feed explicit missingness indicators. That makes them contrast cases rather than direct support.

### Cited Findings
- **Che 2018 (GRU-D):** the theoretical basis for "mask + time since last observation" with trainable decay. The fact that Tang and Wu gave XGBoost only the mask, while GRU-D gets decay, is documented in their texts. — [Tang arXiv](https://export.arxiv.org/abs/1911.10273); [Wu arXiv](https://export.arxiv.org/abs/2103.02164)
- **Pachal & Achar 2022:** encodes missingness patterns "without trying to impute data either before or during model building". It uses daily M5 Walmart retail series, reports **MASE**, applies synthetic masking "with large width windows" (block-type gaps), and includes a GRU-D-based decoder variant. — [OpenAlex abstract](https://api.openalex.org/works/W4306317258); [arXiv 2208.08933](https://export.arxiv.org/abs/2208.08933)
- **Tawakuli 2023:** "existing imputation techniques have different estimation accuracies for isolated and sequence missing instances". It is about imputation accuracy, not forecasting. — [OpenAlex abstract](https://api.openalex.org/works/doi:10.1145/3575809)
- **Hussain 2025:** "explore the impact of random missing data patterns on the MTLF predictions' accuracy". It evaluates imputation techniques with LSTM forecasting at "different percentages of randomly distributed missing data". It is about imputation and does not use a missingness mask as model input. — [OpenAlex abstract](https://api.openalex.org/works/doi:10.3390/electronics14071383)
- **Miao 2023:** compares 19 imputation algorithms on 15 datasets under "various settings of data types, missing mechanisms, missing rates ... post-imputation prediction task". — [OpenAlex abstract](https://api.openalex.org/works/doi:10.1109/tkde.2022.3186498)
- **Zhang 2024 (TII):** uses a "Mask-Transformer data imputation module" (mask modeling to *estimate missing values*) followed by a prediction module, tested on two datasets. The missing rates and patterns tested are **unverified** (full text not reachable; a web search found no details). Its forecasts are point forecasts in the abstract, with no intervals. — [OpenAlex abstract](https://api.openalex.org/works/doi:10.1109/tii.2024.3369671)
- **Meng 2026 (TSTE):** an end-to-end nonparametric *probabilistic* wind power forecasting model with "iterative processes involving imputation for missing data and model training with revised loss". It outperforms two-phase imputation baselines "across various missing rate scenarios". It is imputation-based, and the missingness pattern (point vs block) is **unverified**. — [OpenAlex abstract](https://api.openalex.org/works/doi:10.1109/tste.2025.3611370)
- **Bin Yousuf 2026 (Energy Reports):**
  - It handles missing data with "irradiance-guided resampling and domain-guided imputation based on PV operational status".
  - Its uncertainty comes from "Monte Carlo ensemble calibration and conformal prediction", evaluated with PICP and CRPS.
  - "conformal prediction achieving 93.0% coverage at the 95% confidence level" means it under-covers.
  - The abstract does not say whether the conformal method is split conformal, and it reports no Winkler score and no variation of the missingness level. — [OpenAlex abstract](https://api.openalex.org/works/doi:10.1016/j.egyr.2026.109068)
- **GinAR 2024:** targets "variable missing" in multivariate forecasting, where whole variables or channels are absent. Its title states the scope. — [OpenAlex W4401857089](https://api.openalex.org/works/W4401857089)
- **Lei et al. 2018:** the source for split-conformal prediction intervals, which is SQ2's method. — [OpenAlex W2964060211](https://api.openalex.org/works/W2964060211)

### Inferences
- **Relevance per item:**
  - **RQ (explicit missingness on/off):** Che 2018 (core), Tang 2020, Wu 2021, Pachal 2022, Chen & Guestrin 2016 (XGBoost's native NaN handling is a confounder you should discuss), and Little & Rubin (MCAR definition).
  - **SQ1 (pattern):** Tawakuli 2023 and Marisca 2024 are strong. Pachal 2022 is partial (block masking, but no matched-rate point-vs-block test was confirmed). Hussain 2025 covers random patterns only.
  - **SQ2 (intervals):** Lei 2018 is core. Bin Yousuf 2026 applies conformal prediction to an XGBoost-LSTM but does not vary missingness. Meng 2026 is probabilistic under missingness, but not conformal (quantile/nonparametric per the abstract and index terms).
  - **Gap:** Tang 2020 and Wu 2021 (confirmed).
  - **Model background:** Hochreiter 1997 (LSTM), Bahdanau 2015 (attention), Vaswani 2017 (marginal). No GRU source is listed.
- **Replacement candidates (suggested, not verified here):**
  - Abed 2026 → a forecasting paper that tests XGBoost or tree models under block vs random missingness, or keep Abed only for the LOCF / forward-fill point.
  - Zhang 2024 → only if the full text shows pattern variation. Otherwise it overlaps with Meng as an "imputation inside the model" example.
  - GinAR 2024 → GinAR's variable-missing setting does not match a univariate NN5 setup. A univariate or missingness-indicator paper would fit better.
- **Sources missing from the list.** The thesis also needs sources for MASE (Hyndman & Koehler 2006, IJF), the Winkler score (Winkler 1972, JASA) and the NN5 dataset (NN5 competition / Crone et al., IJF 2011). They can go in the reference list outside the 20 review articles. None of these was verified in this session.
- **Word budget.** With a 5,000-word limit, 20 articles allow roughly 1–2 sentences each in the background section. Prioritise the strong items.

### Gaps
- The full texts of Zhang 2024, Meng 2026, Bin Yousuf 2026, Hussain 2025 and Abed 2026 were not read. Their missingness patterns, missing rates and conformal variants are unverified beyond what the abstracts say.
- The Pachal 2022 point-vs-block design details were only partly read (block masking confirmed; whether there is a direct point-vs-block comparison was not confirmed).
