# Corpus rights and attribution review (2026-12-04)

## Release choice (2026-12-04)

The project owner subsequently requested public distribution of the fitted SVM weights under noncommercial terms and a free, nonproduction Vercel/Render demo. This supersedes the earlier recommendation below to defer public model downloads; it does not supply new evidence about individual review authors' or platforms' rights. The model package now states CC BY-NC-SA 3.0 for rights the project can license and carries source citations, a separate code licence and an explicit third-party-rights notice. No original corpus file is included. The owner should retain the researcher's written reply alongside this record. This remains a risk decision, not a legal determination of complete rights clearance.

## Scope and conclusion

This is a release-planning review of the Deceptive Opinion Spam Corpus v1.4 and the selected character TF-IDF/Linear SVM bundle. It is not a legal opinion or a claim that all underlying review rights are cleared.

**Dr. Ott's reply supports the exact free, noncommercial uses proposed in the user's email.** It is a meaningful positive signal from the corpus contact, not evidence that he speaks for each author or platform whose review text was collected. The corpus README identifies 800 web-sourced reviews from TripAdvisor, Expedia, Hotels.com, Orbitz, Priceline and Yelp, and 800 Mechanical Turk reviews; it does not identify a separate licence or permission for each source review. Neither the archive nor the supplied email establishes those underlying rights.

For planning, a **private model-backed, free, noncommercial demonstration without corpus downloads or reproduced training reviews** has a narrower exposure than publishing the corpus or the fitted model. That is a risk-based recommendation, not a legal clearance. Public deployment still needs a documented owner decision on the residual third-party-rights uncertainty, plus the separate provider and deployment approvals in [deployment preparation](DEPLOYMENT.md). Do not distribute the original review corpus. Defer a public download of the fitted model until its distribution terms and the third-party-text risk in its vocabulary have been reviewed specifically.

## Evidence checked

- The local [corpus archive](https://myleott.com/op_spam_v1.4.zip) README names *Deceptive Opinion Spam Corpus v1.4*, [CC BY-NC-SA 3.0 Unported](https://creativecommons.org/licenses/by-nc-sa/3.0/legalcode), both associated papers and a request to cite the appropriate paper when using the data. The archive is described in [the dataset audit](DATA_AUDIT.md). The local archive's `LICENSE` is the included full licence text.
- In the user-supplied 2026-11-30 email, Dr. Ott was asked about free public inference, private transfer of the trained classifier to a host or registry, and distribution of that classifier with an open-source project. The email ruled out original-dataset redistribution and monetization. He replied on 2026-12-03, “Sure, that seems fine. Good luck with the project.” Preserve the email thread as evidence; the project does not have a signed licence amendment or a statement about each source review.
- The [2011 paper](https://aclanthology.org/P11-1032/) and [2013 paper](https://aclanthology.org/N13-1053/) identify the corpus research and authors. The archive README identifies the source platforms and Mechanical Turk collection. It does not provide per-review author attribution or per-review platform permission.
- The [CC 3.0 legal code](https://creativecommons.org/licenses/by-nc-sa/3.0/legalcode) requires applicable credit when the licensed work or an adaptation/collection is distributed or publicly performed, restricts commercial uses, and applies ShareAlike conditions to distributed or publicly performed adaptations. It also disclaims warranties; it does not establish that the licensor controls third-party material. [Creative Commons' FAQ](https://creativecommons.org/faq/) says a licence reaches only rights the licensor has and third-party material should be marked. [Creative Commons' AI-training guidance](https://creativecommons.org/wp-content/uploads/2025/05/Using-CC-licensed-Works-for-AI-Training.pdf) explains that training and model distribution under an NC licence must remain noncommercial where the licence applies, and that copyright treatment varies by jurisdiction. These sources do not determine whether this particular SVM bundle is a legal adaptation or whether each original review was licensed for this use.

## Recommended artifact handling

| Item | Recommendation |
| --- | --- |
| Project source code and documentation | May be prepared for a separately approved open-source release. State the code licence separately; do not imply it relicenses the corpus or model. |
| Free, noncommercial inference from a privately hosted model | Candidate for a separately approved demo with no displayed training reviews, no corpus download and model kept private. Record acceptance of the remaining third-party-rights uncertainty before model transfer. |
| Public download or public registry of the fitted model | Defer. The fitted character vocabulary may contain fragments from training reviews; its redistribution and applicable licence/share-alike terms need specific review. |
| Original corpus, extracted reviews, training examples or checkpoints | Do not publish or include in the repository, frontend, API responses or release package. Dr. Ott's reply expressly responded to a proposal that would not redistribute the corpus. |
| Commercial use | Outside the described request and the corpus's NC licence. Reassess separately. |

## Attribution to prepare before a public demo

Add a visible “Data and research” credit in the app and repository README, and include it with any separately approved model release. Suggested text:

> ReviewGuard's model was trained on the Deceptive Opinion Spam Corpus v1.4 (CC BY-NC-SA 3.0). Research: Myle Ott, Yejin Choi, Claire Cardie and Jeffrey T. Hancock, “Finding Deceptive Opinion Spam by Any Stretch of the Imagination” (ACL 2011); Myle Ott, Claire Cardie and Jeffrey T. Hancock, “Negative Deceptive Opinion Spam” (NAACL 2013). ReviewGuard's fitted classifier is a separate implementation and is not endorsed by the corpus authors or source review platforms.

Link the corpus source and licence and both paper titles to the URLs above. State that the reviews were used for training, the model is trained on historical English Chicago-hotel reviews, the original corpus is not redistributed, and the app cannot establish fraud or intent. Do not label the entire code repository or model “CC BY-NC-SA” merely because the corpus bears that licence. If the fitted model is later published, review whether a ShareAlike or additional attribution notice applies to that artifact and state its actual terms clearly.

## Remaining question for an authoritative answer

If a definitive rights clearance is needed for public model distribution or the hosted service, ask the corpus rights holder or qualified counsel whether the corpus licence and Dr. Ott's reply cover the web-sourced reviews and Mechanical Turk submissions for those uses, and what model-specific attribution or ShareAlike terms apply. A statement identifying Dr. Ott's authority to grant those permissions would close the main evidence gap. No such statement is in the archive or supplied email.
