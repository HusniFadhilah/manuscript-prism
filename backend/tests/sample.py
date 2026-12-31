"""A fictional manuscript with deliberately planted errors (ground truth for tests and demo)."""

SAMPLE_EN = """# Predicting Student Dropout with Gradient Boosting: A Fictional Demonstration Manuscript

Abstract

This study aims to predict student dropout. We used a total of 1200 students from one university. The proposed model achieved an accuracy of 95.2% on the test data. These results prove that our approach is the first model that solves dropout prediction.

Keywords: dropout, machine learning, education

Introduction

Student dropout is a persistent problem [1]. Earlier work used logistic regression [2, 3]. Tree ensembles are now common [6].

Methods

The dataset was collected from the university records. We included a total of 1250 students, of whom 700 female and 520 male students. All features were normalized using min-max scaling on the entire dataset before splitting. Feature selection was then applied to the whole dataset. The data were randomly split into training and test sets. A random forest was used as a baseline.

Results

The proposed model achieved an accuracy of 92.5% and outperformed the baseline, as shown in Table 1. Of the students, 180 of 1250 (18.4%) dropped out. The difference between groups was significant, t(48) = 1.20, p = .001. Attendance was associated with dropout, χ²(1) = 3.90, p = .048. The effect of major was F(2, 147) = 5.10, p = .007. The odds ratio was 1.80 (95% CI: 2.10, 2.90).

Table 1. Performance of the models on the test data.

| Model | Accuracy | F1 |
|---|---|---|
| Random forest | 89.1 | 0.84 |
| Proposed | 92.5 | 0.88 |

Conclusion

The proposed model will always reduce dropout in every university.

References

[1] Tinto, V. (1975). Dropout from higher education: A theoretical synthesis of recent research. Review of Educational Research, 45(1), 89-125. https://doi.org/10.3102/00346543045001089

[2] Breiman, L. (2001). Random forests. Machine Learning, 45(1), 5-32. https://doi.org/10.1023/A:1010933404324

[3] Sudheesh Kumar, P. T. (2012). Flexible and microporous chitosan hydrogel/nano ZnO composite bandages for wound dressing: in vitro and in vivo evaluation. ACS Applied Materials and Interfaces, 4(5), 2618-2629. https://doi.org/10.1021/am300292v

[4] LeCun, Y., Bengio, Y., & Hinton, G. (2015). Deep learning. Nature, 521(7553), 436-444. https://doi.org/10.1038/nature14539

[5] Nobody, A. (2020). A completely invented study for demonstrating unresolved DOIs. Journal of Examples, 1(1), 1-2. https://doi.org/10.9999/prism.invented.2020
"""

REVIEWS = """Reviewer 1
1. Please report uncertainty for the accuracy estimates using confidence intervals.
2. The data split must be grouped to avoid leakage between training and test sets.
3. Please discuss the limitations of using data from a single university.
4. Add a calibration analysis of the predicted probabilities.
"""

RESPONSE = """Reviewer 1
1. Please report uncertainty for the accuracy estimates.
Response: We added bootstrap confidence intervals for accuracy to the Results section.
2. The data split must be grouped.
Response: We respectfully disagree because each student appears exactly once in the records, so grouping is not necessary.
3. Please discuss limitations.
Response: We added a limitations paragraph: "Our data come from a single university, which limits generalization to other institutions."
4. Add a calibration analysis.
Response: We added a calibration curve to the Results section.
"""

REVISED = SAMPLE_EN.replace(
    "as shown in Table 1.",
    "as shown in Table 1. The bootstrap 95% confidence interval for accuracy was computed from 2000 resamples.",
).replace(
    "Conclusion\n",
    "Limitations\n\nOur data come from a single university, which limits generalization to other institutions.\n\nConclusion\n",
).replace("accuracy of 95.2%", "accuracy of 92.5%")
