# Conformal prediction intervals for time series and under missing data (SQ2 reading-list audit)

Verification method: Crossref REST API and OpenAlex API (queried 2026-11-28) for DOI, volume, issue, pages and citation counts; web search for PMLR/NeurIPS/JMLR page ranges. Direct fetches of proceedings.mlr.press, proceedings.neurips.cc and arxiv.org were blocked in this session's network, so the PMLR/NeurIPS page ranges below come from search-result snippets and reference lists, not from the proceedings pages themselves. Each item says whether it is VERIFIED (Crossref/OpenAlex/official record) or PARTLY VERIFIED.

## Q1. Best peer-reviewed theory/evidence for conformal prediction in time series (non-exchangeable data)

### Takeaway
The five candidate works are all real, peer-reviewed and have been checked. Barber et al. (2023, AoS) is the theory to cite for why split conformal still roughly works without exchangeability (coverage gap bounded by total-variation terms). Xu & Xie (2021/2023), Gibbs & Candès (2021), Zaffran et al. (2022) and Stankevičiūtė et al. (2021) are the main time-series methods and evidence. Two journal versions are stronger citations than their conference versions: Xu & Xie, IEEE TPAMI 2023, and Gibbs & Candès, JMLR 2024.

### Cited Findings
- **Barber, R.F., Candès, E.J., Ramdas, A., Tibshirani, R.J. (2023).** "Conformal prediction beyond exchangeability." *Annals of Statistics* 51(2), 816–845. DOI 10.1214/23-AOS2276. Crossref citation count 463. VERIFIED. — [Crossref/DOI](https://doi.org/10.1214/23-aos2276)
- **Xu, C., Xie, Y. (2021).** "Conformal prediction interval for dynamic time-series" (EnbPI). *Proceedings of the 38th ICML*, PMLR 139, 11559–11569. There is no DOI because PMLR does not mint them. OpenAlex citation count 93. The venue and volume are VERIFIED through OpenAlex (landing page proceedings.mlr.press/v139/xu21h.html). The page range comes from a reference list found via search and is PARTLY VERIFIED. — [OpenAlex record → PMLR](https://proceedings.mlr.press/v139/xu21h.html); [NSF PAR record](https://par.nsf.gov/biblio/10310876-conformal-prediction-interval-dynamic-time-series)
- **Xu & Xie, extended journal version:** "Conformal Prediction for Time Series," *IEEE TPAMI* 45(10), 11575–11587 (2023). DOI 10.1109/TPAMI.2023.3272339. OpenAlex citation count 326. VERIFIED. — [DOI](https://doi.org/10.1109/tpami.2023.3272339)
- **EnbPI and missing data:** a search-engine summary of the arXiv version says Xu & Xie report EnbPI as robust to missing data. In their experiment they impute gaps from recent observations, and marginal coverage over all hours stays at 90% whether or not data are missing. This is PARTLY VERIFIED (search snippet only; the full text could not be fetched). — [arXiv 2010.09107](https://arxiv.org/pdf/2010.09107)
- **Gibbs, I., Candès, E. (2021).** "Adaptive conformal inference under distribution shift" (ACI). *Advances in NeurIPS 34*. The venue and volume are VERIFIED through OpenAlex (NeurIPS proceedings landing page). The pages 1660–1672 come from a third-party reference list and are PARTLY VERIFIED. The DOI field is arXiv only (10.48550/arXiv.2106.00170). OpenAlex citation count 914. — [NeurIPS proceedings](https://proceedings.neurips.cc/paper_files/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html)
- **Gibbs & Candès, journal follow-up:** "Conformal inference for online prediction with arbitrary distribution shifts," *JMLR* 25(162), 1–36 (2024). VERIFIED through the JMLR BibTeX. It adapts ACI's step size over time, so the rate of shift does not need to be known in advance. — [JMLR](https://www.jmlr.org/papers/v25/22-1218.html); [bib](https://jmlr.org/papers/v25/22-1218.bib)
- **Stankevičiūtė, K., Alaa, A.M., van der Schaar, M. (2021).** "Conformal time-series forecasting" (CF-RNN). *Advances in NeurIPS 34*. The venue is VERIFIED. The page range was NOT verified: 6216–6228 is often cited, but no source confirmed it. The method extends inductive (split) conformal prediction to multi-horizon RNN forecasters. It assumes exchangeability across independent series rather than across time steps, and applies a Bonferroni-style correction over horizons. — [NeurIPS proceedings](https://proceedings.neurips.cc/paper/2021/hash/312f1ba2a72318edaaa995a67835fad5-Abstract.html); [code](https://github.com/kamilest/conformal-rnn)
- **Zaffran, M., Féron, O., Goude, Y., Josse, J., Dieuleveut, A. (2022).** "Adaptive conformal predictions for time series" (AgACI). *Proceedings of the 39th ICML*, PMLR 162, 25834–25866. Venue and pages are VERIFIED through search snippets of the PMLR page and OpenAlex. OpenAlex citation count 390. The abstract argues that ACI is a good procedure for time series with general dependence, and the paper proposes AgACI, a parameter-free online aggregation over ACI step sizes. The application is electricity price forecasting. — [PMLR](https://proceedings.mlr.press/v162/zaffran22a.html)
- **Other well-placed peer-reviewed time-series conformal work (OpenAlex, VERIFIED):**
  - Angelopoulos, Candès, Tibshirani, "Conformal PID control for time series prediction," NeurIPS 36 (2023), 23047–23074, DOI 10.52202/075280-1000. — [DOI](https://doi.org/10.52202/075280-1000)
  - Xu & Xie, "Sequential predictive conformal inference for time series" (SPCI), ICML 2023, PMLR 202. — [PMLR](https://proceedings.mlr.press/v202/xu23r.html)
  - Auer et al., "Conformal prediction for time series with modern Hopfield networks," NeurIPS 36 (2023), 56027–56074. — [DOI](https://doi.org/10.52202/075280-2444)
  - Sun & Yu, "Copula conformal prediction for multi-step time series forecasting," ICLR 2024. — [ICLR](https://proceedings.iclr.cc/paper_files/paper/2024/hash/8707924df5e207fa496f729f49069446-Abstract-Conference.html)
  - Schlembach et al., "Conformal multistep-ahead multivariate time-series forecasting," *Machine Learning* 114(7) (2025). — [DOI](https://doi.org/10.1007/s10994-024-06722-9)
- **Benchmark evidence (preprint, NOT peer-reviewed):** a 2026 survey/benchmark reportedly finds that several popular methods, including EnbPI and SPCI, miss the nominal 90% coverage, with SPCI under-covering most. This comes from a search snippet only. — [arXiv 2601.18509](https://arxiv.org/pdf/2601.18509)

### Inferences
- The thesis uses static split-conformal intervals. Barber et al. (2023) is the natural justification: with fixed weights, the coverage loss under non-exchangeability is bounded by how far the calibration and test residual distributions are from exchangeable. This gives a principled reason to expect some under-coverage on NN5 if residuals drift between the calibration and test windows.
- ACI (Gibbs & Candès 2021) and AgACI (Zaffran et al. 2022) are the standard remedies. Even if the thesis does not implement them, they belong in the discussion as the reason static split CP may not reach 90%.
- CF-RNN is the closest methodological analogue for LSTM/GRU multi-horizon forecasting with split conformal. It is worth adding.

### Gaps
- PMLR and NeurIPS pages could not be opened directly (blocked network), so the following should be checked on the official pages before final submission: the Stankevičiūtė et al. page range, the Gibbs & Candès (2021) end page (1672), and the Xu & Xie (2021) pages (11559–11569).
- NeurIPS 2021 and ICML papers have no publisher DOI. Cite them by proceedings volume and page plus a URL.

## Q2. Conformal prediction with missing values: Zaffran et al. 2023 and follow-ups. Does giving the mask help coverage?

### Takeaway
Zaffran, Dieuleveut, Josse & Romano (ICML 2023) is the key peer-reviewed reference for SQ2. Split CP on imputed data keeps *marginal* coverage for any missingness distribution and almost any imputation. However, coverage *conditional on the missing pattern* can fail, with under-coverage for some patterns. Restoring mask-conditional validity (MCV) needs a dedicated procedure, missing-data augmentation (CP-MDA), not just adding mask features. Fan et al. (AISTATS 2026) is a peer-reviewed follow-up that extends MCV beyond MCAR.

### Cited Findings
- **Zaffran, M., Dieuleveut, A., Josse, J., Romano, Y. (2023).** "Conformal prediction with missing values." *Proceedings of the 40th ICML*, PMLR 202, 40578–40604. Pages VERIFIED through a search snippet of PMLR and OpenAlex's first page. Also indexed in ACM DL (10.5555/3618408.3620108); arXiv DOI 10.48550/arXiv.2306.02732. OpenAlex citation count 46. — [PMLR](https://proceedings.mlr.press/v202/zaffran23a.html); [ACM DL](https://dl.acm.org/doi/10.5555/3618408.3620108)
- **Abstract, retrieved from OpenAlex:**
  - The marginal coverage guarantee of conformal prediction holds on imputed data for any missingness distribution and almost all imputation functions.
  - Average coverage varies by missing pattern: conformal methods tend to under-cover the response conditionally on some missing patterns.
  - The proposed "missing data augmentation" (a generalized conformalized quantile regression) yields intervals that are valid conditionally on the missing patterns, despite their exponential number.
  - A universally consistent quantile regressor trained on imputed data is Bayes-optimal for the pinball risk.
  - In the linear-model case, missing values induce heteroskedasticity.
  - Experiments use synthetic data and critical-care data.
  - — [OpenAlex abstract of PMLR paper](https://proceedings.mlr.press/v202/zaffran23a.html)
- **Fan, J., Park, J., Vo, T.P.T., Brunel, N. (2026).** "Mask-conditional conformal prediction: valid uncertainty for all missing data mechanisms." *AISTATS 2026*, PMLR 300. Venue and volume VERIFIED through OpenAlex; pages not given. The paper proposes a "preimpute-mask-then-correct" split-CP framework with reweighted conformal calibration after multiple imputation. It proves marginal coverage and MCV for general missing-data mechanisms (beyond MCAR) and reports narrower intervals than earlier MCV methods. — [PMLR](https://proceedings.mlr.press/v300/fan26a.html)
- **Survey context:** Zhou et al., "Conformal prediction: a data perspective," *ACM Computing Surveys* 58(2), 1–37 (2025), DOI 10.1145/3736575. It covers conformal methods under data issues, including missingness. — [DOI](https://doi.org/10.1145/3736575)

### Inferences
- **What Zaffran et al. 2023 implies for the thesis's mask + time-since-last-observation design.** Under MCAR, split CP on imputed or zero-filled inputs should keep *overall* empirical coverage close to 90% at every retention level (100/70/50/30/10%), as long as calibration and test sets share the same missingness rate and the data are close to exchangeable. Adding the mask therefore should not be expected to change *marginal* coverage much. Where it can matter is:
  - interval *efficiency*, that is width and therefore the Winkler score;
  - coverage *conditional* on how sparse the recent input window is.
- The thesis could report coverage stratified by missingness in the input window (for example, the number of missing lags), not only overall coverage. Zaffran et al. show that this is where under-coverage appears.
- **Status of the claim "mask features alone do not ensure MCV".** I believe the paper's experiments include CQR with the mask concatenated as features, and that this still under-covers some patterns compared with CP-MDA. This could not be confirmed against the full text in this session. Treat it as UNVERIFIED until checked in the PMLR PDF, Section 5 or 6.
- **Scope caveat:** both papers concern i.i.d. tabular regression with missing *covariates*. Neither concerns time series. Transferring their results to NN5 lag windows is an analogy, and the thesis should say so.

### Gaps
- No peer-reviewed 2024–2025 paper was found that combines conformal prediction, missing values *in time series inputs*, and a coverage analysis. A search-engine summary also noted that this combination is absent.
- The Zaffran et al. 2024 preprint "Predictive uncertainty quantification with missing covariates" did not appear as a peer-reviewed venue in OpenAlex. Treat it as a preprint (UNVERIFIED as peer-reviewed).

## Q3. Interval scoring: Winkler 1972 and Gneiting & Raftery 2007

### Takeaway
Both references are verified. Cite Winkler (1972) as the origin of the interval score. Cite Gneiting & Raftery (2007) for the formal interval score and its proof of proper scoring. In that formulation the score at level α is the interval width plus (2/α) times the amount by which the observation falls outside the interval.

### Cited Findings
- **Winkler, R.L. (1972).** "A decision-theoretic approach to interval estimation." *JASA* 67(337), 187–191. DOI 10.1080/01621459.1972.10481224. Crossref citation count 252. VERIFIED. — [DOI](https://doi.org/10.1080/01621459.1972.10481224)
- **Gneiting, T., Raftery, A.E. (2007).** "Strictly proper scoring rules, prediction, and estimation." *JASA* 102(477), 359–378. DOI 10.1198/016214506000001437. Crossref citation count 5,086. VERIFIED. Do not cite the 2004/2005 technical-report DOIs (10.21236/ada459827, 10.21236/ada454828). — [DOI](https://doi.org/10.1198/016214506000001437)

### Inferences
- The interval-score formula is S_α(l,u;y) = (u−l) + (2/α)(l−y)·1{y<l} + (2/α)(y−u)·1{y>u}. It appears in Gneiting & Raftery's section on interval forecasts (from domain knowledge; the section and equation number were not re-checked here). For 90% intervals, α = 0.1, so the penalty factor is 20.
- The interval score is proper for central (1−α) intervals. It rewards narrow intervals only when they keep coverage, which makes it a suitable complement to empirical coverage for SQ2.

### Gaps
- The section and equation numbers in Gneiting & Raftery could not be re-checked against the full text in this session.

## Q4. Empirical 2020–2026 studies of conformal or prediction-interval coverage under missing data in forecasting

### Takeaway
Direct evidence is thin. The best peer-reviewed forecasting studies treat missing data with probabilistic (quantile) models in energy forecasting, not with conformal prediction. The current list's Meng, Guo & Zhao (2026) is legitimate but is quantile-based, not conformal. EnbPI's missing-data experiment is the closest conformal evidence.

### Cited Findings
- **Meng, Guo, Zhao (2026).** "Probabilistic wind power forecasting with missing data tolerance: an end-to-end nonparametric approach." *IEEE Trans. Sustainable Energy* 17(2), 1202–1213. DOI 10.1109/TSTE.2025.3611370. VERIFIED (Crossref). It was published online in 2025 (DOI year) and is in the April 2026 issue.
  - The method trains a nonparametric deep forecaster end-to-end, iterating between imputation and training.
  - It reports better performance than two-phase "impute then forecast" pipelines and its parametric counterpart, across missing rates.
  - It contains no conformal step.
  - — [DOI](https://doi.org/10.1109/tste.2025.3611370)
- **Wen (2024).** "Probabilistic wind power forecasting resilient to missing values: an adaptive quantile regression approach." *Energy* 300, 131544. DOI 10.1016/j.energy.2024.131544. Crossref citation count 41. VERIFIED. This is another quantile-based (non-conformal) study of interval quality under missing values. Only the title and metadata were checked. — [DOI](https://doi.org/10.1016/j.energy.2024.131544)
- **Xu & Xie EnbPI:** reports roughly 90% marginal coverage on solar or energy data whether or not missing data are present (imputation from recent observations). PARTLY VERIFIED through a snippet. — [arXiv 2010.09107](https://arxiv.org/pdf/2010.09107)

### Inferences
- The SQ2 design (mask/time-since information × MCAR retention × conformal coverage and Winkler score) appears to fill a real gap. The thesis can say this, with the caveat that the search was not exhaustive.
- Meng et al. fits the "missing data harms probabilistic forecasts; end-to-end handling helps" argument. It should not be cited as conformal evidence.

### Gaps
- No peer-reviewed study was found that measures split-conformal coverage across increasing MCAR rates in a forecasting benchmark such as NN5 or M4.

## Q5. Is Lei et al. 2018 the right theory citation? Is Bin Yousuf et al. 2026 solid, and does it really use conformal prediction on a missing-data pipeline?

### Takeaway
Lei et al. (2018, JASA) is a correct and strong primary citation for *split* conformal theory, and it should stay. Add Angelopoulos & Bates (2023) as the accessible tutorial. Add Barber et al. (2023) for the non-exchangeable case that time series need. Vovk et al. is optional, as the foundational book. Bin Yousuf et al. (2026) is a real, peer-reviewed Energy Reports paper that does combine imputation with conformal intervals. However, it is applied evidence from a solar-PV setting, not methodological evidence. It also does not isolate the effect of missingness on coverage.

### Cited Findings
- **Lei, J., G'Sell, M., Rinaldo, A., Tibshirani, R.J., Wasserman, L. (2018).** "Distribution-free predictive inference for regression." *JASA* 113(523), 1094–1111. DOI 10.1080/01621459.2017.1307116. Crossref citation count 1,045. VERIFIED. It is the standard reference for split conformal regression and its finite-sample marginal coverage under exchangeability. — [DOI](https://doi.org/10.1080/01621459.2017.1307116)
- **Angelopoulos, A.N., Bates, S. (2023).** "Conformal prediction: a gentle introduction." *Foundations and Trends in Machine Learning* 16(4), 494–591. DOI 10.1561/2200000101. Crossref citation count 1,206. VERIFIED. It is peer-reviewed (FnT monograph). — [DOI](https://doi.org/10.1561/2200000101)
- **Vovk, V., Gammerman, A., Shafer, G.** *Algorithmic Learning in a Random World.* The 2nd edition (Springer, 2022) is VERIFIED: DOI 10.1007/978-3-031-06649-8. The 1st edition (Springer, 2005) is the classic origin of conformal prediction. Its DOI was not re-checked here. — [DOI](https://doi.org/10.1007/978-3-031-06649-8)
- **Bin Yousuf, Akter, Noor, Hoque, Ahmed (2026).** "A hybrid XGBoost-LSTM model with physics-informed features and uncertainty quantification for solar power forecasting." *Energy Reports* 15, article 109068 (June 2026). DOI 10.1016/j.egyr.2026.109068. VERIFIED (Crossref). Citation count 14 (Crossref) / 23 (OpenAlex). — [DOI](https://doi.org/10.1016/j.egyr.2026.109068)
- **What the Bin Yousuf abstract says (from OpenAlex):**
  - The pipeline targets "pervasive missing data, irregular sampling," using irradiance-guided resampling and domain-guided imputation based on PV operational status.
  - Uncertainty comes from Monte Carlo ensemble calibration *and* conformal prediction, evaluated with PICP and CRPS.
  - Data are UNISOLAR: more than 2.7 million samples at 15-minute resolution from 42 sites.
  - Reported results are 93.0% conformal coverage at the 95% level, and RMSE 2.57 kWh with R² 0.934.
  - — [DOI](https://doi.org/10.1016/j.egyr.2026.109068)
- **Venue:** *Energy Reports* is an Elsevier peer-reviewed open-access journal (publisher confirmed through the Crossref DOI prefix 10.1016). Its standing is mid-tier and applied. This assessment comes from general knowledge; no metrics were retrieved.

### Inferences
- Bin Yousuf et al. does use conformal prediction on top of an imputation pipeline. But imputation is a preprocessing step there, not an experimental factor: the abstract reports no varying of missingness rates and no mask ablation. Its 93% coverage at a 95% target is mild under-coverage, which is a useful real-world example that split CP under temporal dependence can fall short.
- The paper matches the thesis's model family (XGBoost plus LSTM) and is useful as applied, domain-adjacent evidence. It should not carry methodological claims about missingness and coverage. Zaffran et al. (2023) should carry those.
- **Recommended core set for SQ2:**
  - Lei et al. 2018 (split CP theory);
  - Barber et al. 2023 (non-exchangeable theory);
  - Zaffran et al. 2023 (missing values and the mask);
  - one time-series method, either Gibbs & Candès 2021 / Zaffran et al. 2022, or Stankevičiūtė et al. 2021;
  - Gneiting & Raftery 2007 plus Winkler 1972 (score);
  - Angelopoulos & Bates 2023 (tutorial, optional).
- **Lower priority:** Bin Yousuf 2026 and Meng et al. 2026, as applied evidence.

### Gaps
- The full text of Bin Yousuf et al. was not accessed, so the following are unconfirmed: whether calibration uses split, cross or rolling CP, and whether coverage was ever compared across missingness levels.
- No journal-metrics data (CiteScore or Impact Factor) for Energy Reports was retrieved.
