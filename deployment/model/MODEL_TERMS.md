# Model terms and attribution

The `pipeline.joblib` model and its `manifest.json` are made public for **noncommercial** reuse under [Creative Commons Attribution-NonCommercial-ShareAlike 3.0 Unported (CC BY-NC-SA 3.0)](https://creativecommons.org/licenses/by-nc-sa/3.0/legalcode), to the extent the ReviewGuard project has rights to license them. This notice does not grant rights in the original review texts or change the corpus's licence. The repository's code licence does not apply to these model files.

The model was fitted on the [Deceptive Opinion Spam Corpus v1.4](https://myleott.com/op_spam_v1.4.zip), whose README identifies CC BY-NC-SA 3.0 and requests citation of the associated papers:

- Myle Ott, Yejin Choi, Claire Cardie and Jeffrey T. Hancock. [“Finding Deceptive Opinion Spam by Any Stretch of the Imagination”](https://aclanthology.org/P11-1032/), ACL 2011.
- Myle Ott, Claire Cardie and Jeffrey T. Hancock. [“Negative Deceptive Opinion Spam”](https://aclanthology.org/N13-1053/), NAACL 2013.

Credit ReviewGuard as the fitter of this character TF-IDF and Linear SVM bundle, link this notice and the corpus licence, and mark any changes to the model. Do not imply endorsement by the corpus authors or review platforms. The original corpus is not included. The corpus has web-sourced and crowd-written reviews; the [rights assessment](../../docs/RIGHTS_REVIEW.md) explains residual third-party-rights uncertainty. The model is not validated for product reviews, new languages or real-world fraud detection. It returns a signed decision margin, not a fraud probability.

The linked CC licence restricts commercial use and applies ShareAlike conditions where its terms apply. It is not an unrestricted open-source licence. No broader commercial permission is granted here.
