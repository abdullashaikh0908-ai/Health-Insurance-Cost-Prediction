import os, csv, math
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
import joblib

BASE=os.path.dirname(__file__)
DATA_PATH=os.path.join(BASE,"data","insurance_training.csv")
MODEL_PATH=os.path.join(BASE,"data","insurance_model.joblib")

def create_demo_dataset():
    os.makedirs(os.path.dirname(DATA_PATH),exist_ok=True)
    if os.path.exists(DATA_PATH): return
    import random
    random.seed(41)
    with open(DATA_PATH,"w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(["age","sex","bmi","children","smoker","region","charges"])
        for _ in range(1200):
            age=random.randint(18,64); sex=random.choice(["female","male"])
            bmi=round(random.uniform(16,48),1); children=random.randint(0,5)
            smoker=random.choices(["yes","no"],[.2,.8])[0]; region=random.choice(["northeast","northwest","southeast","southwest"])
            region_adj={"northeast":250,"northwest":-100,"southeast":400,"southwest":-200}[region]
            cost=2200+age*255+bmi*105+children*430+(23000 if smoker=="yes" else 0)+region_adj+random.gauss(0,2200)
            w.writerow([age,sex,bmi,children,smoker,region,round(max(900,cost),2)])

def train_model():
    create_demo_dataset()
    import pandas as pd
    data=pd.read_csv(DATA_PATH)
    features=["age","sex","bmi","children","smoker","region"]
    numeric=["age","bmi","children"]; categorical=["sex","smoker","region"]
    prep=ColumnTransformer([("num",StandardScaler(),numeric),("cat",OneHotEncoder(handle_unknown="ignore"),categorical)])
    model=Pipeline([("prep",prep),("regressor",RandomForestRegressor(n_estimators=180,min_samples_leaf=2,random_state=42,n_jobs=-1))])
    model.fit(data[features],data["charges"])
    joblib.dump(model,MODEL_PATH)

def predict_cost(age,sex,bmi,children,smoker,region):
    if not os.path.exists(MODEL_PATH): train_model()
    import pandas as pd
    model=joblib.load(MODEL_PATH)
    row=pd.DataFrame([{"age":age,"sex":sex,"bmi":bmi,"children":children,"smoker":smoker,"region":region}])
    return round(float(model.predict(row)[0]),2)

if __name__=="__main__": train_model()
