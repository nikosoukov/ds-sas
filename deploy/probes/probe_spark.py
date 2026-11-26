import sys, os, importlib.metadata as md
print(sys.version)
for p in ["pyspark", "pandas", "numpy", "pyarrow", "scikit-learn", "mlflow", "mlflow-skinny", "synapseml", "flaml", "lightgbm", "xgboost", "shap", "matplotlib", "scipy", "duckdb", "deltalake", "openpyxl", "pyreadstat", "ds-sas-helpers"]:
    try:
        print(p, md.version(p))
    except Exception:
        print(p, "MISSING")
print("spark", spark.version)
print("synapseml jar:", [j for j in spark.sparkContext._jsc.sc().listJars().toString().split(",") if "synapseml" in j][:2] if hasattr(spark.sparkContext._jsc.sc(), "listJars") else "n/a")
print("mount:", os.path.exists("/lakehouse/default"), os.listdir("/lakehouse/default")[:5] if os.path.exists("/lakehouse/default") else "")
print("flavors:", [m for m in ("mlflow.spark", "mlflow.sklearn", "mlflow.lightgbm") ])
import mlflow
print("tracking uri:", mlflow.get_tracking_uri())
try:
    import data_gen; print("data_gen", data_gen.__file__)
except Exception as e:
    print("data_gen missing", e)
