"""Tests for the feature code. They need the saved model: run `python src/train.py` first."""
import joblib
import pandas as pd
import pytest

from src.features import (CATEGORICAL, DB_PATH, FEATURES, LEAKAGE, MODEL_PATH, NUMERIC,
                          TARGET, add_time_features, load_data)


def test_no_leakage():
    """The model may never see a leakage column. This test stops leakage slipping in later."""
    overlap = set(FEATURES) & set(LEAKAGE)
    assert overlap == set(), f"leakage columns used as features: {overlap}"


def test_target_is_not_a_feature():
    assert TARGET in LEAKAGE
    assert TARGET not in FEATURES


def test_feature_lists_have_no_duplicates():
    assert len(FEATURES) == len(set(FEATURES))
    assert set(CATEGORICAL).isdisjoint(NUMERIC)


def test_time_features_numbering():
    """Pins the numbering used in training: Monday is 0. This guards against train/serve skew."""
    monday_1pm = pd.DataFrame({"order_date": pd.to_datetime(["2018-01-29 13:05:00"])})
    row = add_time_features(monday_1pm).iloc[0]
    assert row["order_month"] == 1
    assert row["order_weekday"] == 0
    assert row["order_hour"] == 13


@pytest.mark.skipif(not DB_PATH.exists(), reason="database missing: run python src/ingest.py first")
def test_loaded_data_has_every_feature_column():
    df = load_data(DB_PATH, since="2018-01-25")
    assert set(FEATURES) <= set(df.columns)
    assert (df["order_date"] >= pd.Timestamp("2018-01-25")).all()
    assert (df["is_cancelled"] == 0).all()


@pytest.mark.skipif(not MODEL_PATH.exists(), reason="model missing: run python src/train.py first")
def test_features_match_what_the_model_was_trained_on():
    """Same columns, in the same order, as the model saw during training."""
    model = joblib.load(MODEL_PATH)
    assert list(model.feature_names_in_) == FEATURES
