"""A model with its own decision threshold for Critical (my addition, ADR 7).

A forest normally says Critical only when that label wins the vote. Missing a Critical is worse than a false alarm
(assumption A3), so this wrapper says Critical whenever the share of trees voting Critical reaches `threshold`
(chosen in experiments/improve_model.py on training patients only). Otherwise it gives the usual answer, with
Critical left out. It lives in app/ so the API container can load the saved model.
"""
import numpy as np


class CriticalThreshold:
    def __init__(self, model, threshold):
        self.model, self.threshold = model, threshold
        self.classes_ = model.classes_

    def predict_proba(self, X):
        return self.model.predict_proba(X)

    def predict(self, X):
        proba = self.model.predict_proba(X)
        classes = list(self.classes_)
        critical = classes.index("Critical")
        others = proba.copy()
        others[:, critical] = -1                                  # the best label that is NOT Critical
        fallback = np.array(classes, dtype=object)[others.argmax(axis=1)]
        return np.where(proba[:, critical] >= self.threshold, "Critical", fallback)
