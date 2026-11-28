"""Train and export a small decision tree on synthetic rehearsal observations."""

import json
from pathlib import Path
from random import Random

from sklearn.tree import DecisionTreeClassifier


def observation(rng):
    raised, playing, noisy = rng.choices((0, 1), k=3)
    movement = -1 if rng.random() < 0.1 else rng.randint(0, 100)
    sound = -1 if rng.random() < 0.1 else rng.randint(0, 100)
    if sound >= 78 or (sound >= 64 and raised and movement < 55):
        profile = "sound"
    elif playing and movement >= 56:
        profile = "play"
    elif raised:
        profile = "general"
    elif noisy:
        profile = "noisy_activity"
    elif playing:
        profile = "play"
    else:
        profile = "none"
    return [raised, movement, sound, playing, noisy], profile


def export(model, node=0):
    tree = model.tree_
    if tree.children_left[node] == tree.children_right[node]:
        return model.classes_[tree.value[node][0].argmax()]
    return [int(tree.feature[node]), float(tree.threshold[node]),
            export(model, tree.children_left[node]), export(model, tree.children_right[node])]


if __name__ == "__main__":
    rng = Random(28)
    features, labels = zip(*(observation(rng) for _ in range(8000)))
    model = DecisionTreeClassifier(max_depth=8, min_samples_leaf=16, random_state=28)
    model.fit(features, labels)
    output = Path(__file__).resolve().parents[1] / "empath" / "turtle-checkin-tree.json"
    output.write_text(json.dumps(export(model), indent=2) + "\n")
    holdout_x, holdout_y = zip(*(observation(rng) for _ in range(2000)))
    print(f"{len(features)} synthetic training windows, {len(holdout_x)} separate synthetic holdout windows. "
          f"Policy agreement: {model.score(holdout_x, holdout_y):.1%}.")
