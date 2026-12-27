from datetime import timedelta

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from services.database import get_db_connection


MIN_SAMPLES_PER_CLASS = 5
NUMERIC_FEATURES = [
    "distance_km",
    "warehouse_processing_hours",
    "days_promised",
    "order_weekday",
]
CATEGORICAL_FEATURES = [
    "origin",
    "destination",
    "traffic_condition",
    "weather_condition",
]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
FEATURE_LABELS = {
    "distance_km": "Distance",
    "warehouse_processing_hours": "Warehouse processing time",
    "days_promised": "Promised delivery window",
    "order_weekday": "Order weekday",
    "origin": "Origin",
    "destination": "Destination",
    "traffic_condition": "Traffic condition",
    "weather_condition": "Weather condition",
}


class PredictionDataInsufficient(Exception):
    def __init__(self, readiness):
        self.readiness = readiness
        super().__init__(readiness["message"])


def _load_training_data():
    connection = get_db_connection()
    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        cursor.execute(
            """
            SELECT
              s.distance_km,
              s.warehouse_processing_hours,
              s.traffic_condition,
              s.weather_condition,
              r.origin,
              r.destination,
              DATEDIFF(s.expected_delivery_date, s.order_date) AS days_promised,
              WEEKDAY(s.order_date) AS order_weekday,
              s.delivery_status,
              s.actual_delivery_date,
              s.expected_delivery_date,
              s.order_date
            FROM shipments s
            JOIN routes r ON r.route_id = s.route_id
            WHERE s.delivery_status = 'delayed'
              OR (
                s.delivery_status = 'delivered'
                AND s.actual_delivery_date IS NOT NULL
              )
            """,
            (),
        )
        rows = cursor.fetchall()
        for row in rows:
            row["is_delayed"] = int(
                row["delivery_status"] == "delayed"
                or row["actual_delivery_date"] > row["expected_delivery_date"]
            )
            row["delivery_days"] = (
                (row["actual_delivery_date"] - row["order_date"]).days
                if row["actual_delivery_date"] is not None
                else None
            )
        return pd.DataFrame(rows)
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()


def _readiness(history):
    if history.empty:
        delayed_count = 0
        on_time_count = 0
        completed_count = 0
    else:
        delayed_count = int(history["is_delayed"].sum())
        on_time_count = int((history["is_delayed"] == 0).sum())
        completed_count = int(history["delivery_days"].notna().sum())

    ready = (
        delayed_count >= MIN_SAMPLES_PER_CLASS
        and on_time_count >= MIN_SAMPLES_PER_CLASS
        and completed_count >= MIN_SAMPLES_PER_CLASS
    )
    if ready:
        message = "Model is ready using recorded shipment history."
    else:
        message = (
            "Add more completed shipment history before predicting. "
            f"The model needs at least {MIN_SAMPLES_PER_CLASS} on-time and "
            f"{MIN_SAMPLES_PER_CLASS} delayed records; it currently has "
            f"{on_time_count} on-time, {delayed_count} delayed, and "
            f"{completed_count} completed records."
        )
    return {
        "ready": ready,
        "message": message,
        "minimum_per_class": MIN_SAMPLES_PER_CLASS,
        "labeled_shipments": on_time_count + delayed_count,
        "on_time_shipments": on_time_count,
        "delayed_shipments": delayed_count,
        "completed_shipments": completed_count,
    }


def get_prediction_readiness():
    return _readiness(_load_training_data())


def _preprocessor():
    return ColumnTransformer(
        transformers=[
            (
                "numeric",
                Pipeline([("imputer", SimpleImputer(strategy="median"))]),
                NUMERIC_FEATURES,
            ),
            (
                "categorical",
                Pipeline([
                    ("imputer", SimpleImputer(strategy="most_frequent")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore")),
                ]),
                CATEGORICAL_FEATURES,
            ),
        ],
    )


def _pipeline(model):
    return Pipeline([
        ("preprocessor", _preprocessor()),
        ("model", model),
    ])


def _feature_importance(model):
    encoded_names = model.named_steps["preprocessor"].get_feature_names_out()
    importance_by_feature = {}
    for encoded_name, importance in zip(
        encoded_names,
        model.named_steps["model"].feature_importances_,
    ):
        feature_name = encoded_name.split("__", 1)[-1]
        source_name = next(
            (
                name for name in FEATURES
                if feature_name == name or feature_name.startswith(f"{name}_")
            ),
            feature_name,
        )
        importance_by_feature[source_name] = (
            importance_by_feature.get(source_name, 0.0) + float(importance)
        )
    total = sum(importance_by_feature.values()) or 1.0
    return [
        {
            "factor": FEATURE_LABELS.get(name, name.replace("_", " ").title()),
            "importance": round(importance / total, 4),
        }
        for name, importance in sorted(
            importance_by_feature.items(),
            key=lambda item: item[1],
            reverse=True,
        )[:6]
    ]


def _training_metrics(history):
    features = history[FEATURES]
    labels = history["is_delayed"].astype(int)
    train_features, test_features, train_labels, test_labels = train_test_split(
        features,
        labels,
        test_size=0.25,
        random_state=42,
        stratify=labels,
    )
    validation_model = _pipeline(
        RandomForestClassifier(
            n_estimators=160,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        )
    )
    validation_model.fit(train_features, train_labels)
    predictions = validation_model.predict(test_features)
    return {
        "accuracy": round(float(accuracy_score(test_labels, predictions)), 4),
        "precision": round(float(precision_score(
            test_labels,
            predictions,
            zero_division=0,
        )), 4),
        "recall": round(float(recall_score(
            test_labels,
            predictions,
            zero_division=0,
        )), 4),
        "f1_score": round(float(f1_score(
            test_labels,
            predictions,
            zero_division=0,
        )), 4),
        "validation_shipments": int(len(test_labels)),
    }


def predict_delivery(payload):
    history = _load_training_data()
    readiness = _readiness(history)
    if not readiness["ready"]:
        raise PredictionDataInsufficient(readiness)

    training_metrics = _training_metrics(history)
    classifier = _pipeline(
        RandomForestClassifier(
            n_estimators=160,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=42,
            n_jobs=-1,
        )
    )
    classifier.fit(history[FEATURES], history["is_delayed"].astype(int))
    sample = pd.DataFrame([payload], columns=FEATURES)
    class_index = list(classifier.named_steps["model"].classes_).index(1)
    delayed_probability = float(classifier.predict_proba(sample)[0][class_index])

    completed = history[history["delivery_days"].notna()]
    regressor = _pipeline(
        RandomForestRegressor(
            n_estimators=120,
            min_samples_leaf=2,
            random_state=42,
            n_jobs=-1,
        )
    )
    regressor.fit(completed[FEATURES], completed["delivery_days"])
    estimated_days = max(
        0.0,
        float(regressor.predict(sample)[0]),
    )
    probability_percent = round(delayed_probability * 100, 1)
    risk_level = (
        "Low" if delayed_probability < 0.33
        else "Medium" if delayed_probability < 0.66
        else "High"
    )
    estimated_date = payload["order_date"] + timedelta(days=round(estimated_days))

    return {
        "delayed_probability": probability_percent,
        "risk_level": risk_level,
        "predicted_to_be_delayed": delayed_probability >= 0.5,
        "estimated_delivery_days": round(estimated_days, 1),
        "estimated_delivery_date": estimated_date.isoformat(),
        "expected_delivery_date": payload["expected_delivery_date"].isoformat(),
        "feature_importance": _feature_importance(classifier),
        "training": {
            **readiness,
            **training_metrics,
            "model": "Random Forest",
        },
    }
