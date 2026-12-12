import os
import pandas as pd

RAW_FOLDER = "data/raw"

for filename in sorted(os.listdir(RAW_FOLDER)):
    if filename.endswith(".csv"):
        path = os.path.join(RAW_FOLDER, filename)
        df = pd.read_csv(path)

        print("\n" + "=" * 65)
        print("DATASET:", filename)
        print("=" * 65)

        print("Rows:", len(df))
        print("Columns:", len(df.columns))
        print("Duplicate rows:", df.duplicated().sum())

        print("\nMissing values:")
        print(df.isnull().sum())

        print("\nData types:")
        print(df.dtypes)

        print("\nUnique values:")
        print(df.nunique())
