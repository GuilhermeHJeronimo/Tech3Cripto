import pandas as pd

def make_features(df: pd.DataFrame):
    df = df.sort_values("ts_utc").set_index("ts_utc")
    df["ret"] = df["close"].pct_change().fillna(0)
    for lag in [1,3,6,12,24]:
        df[f"ret_lag{lag}"] = df["ret"].shift(lag)
    for win in [6,12,24]:
        df[f"vol_{win}"] = df["ret"].rolling(win).std()
    df["hour"] = df.index.hour
    df["dow"] = df.index.dayofweek
    return df.dropna()
