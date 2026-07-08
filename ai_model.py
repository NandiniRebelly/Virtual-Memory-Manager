from sklearn.tree import DecisionTreeClassifier


class AIPredictor:
    """
    Tiny decision-tree model that learns from the observed access sequence
    and tries to predict the *next* page after a given page. When it's
    confident, that prediction is used to pick an eviction victim instead
    of a fixed FIFO/LRU/MRU rule.
    """

    def __init__(self):
        self.model = DecisionTreeClassifier()
        self.trained = False

    def train(self, history):
        if len(history) < 4:
            return

        X = [[history[i]] for i in range(len(history) - 1)]
        y = history[1:]

        self.model.fit(X, y)
        self.trained = True

    def predict(self, page):
        if not self.trained:
            return None

        return self.model.predict([[page]])[0]
