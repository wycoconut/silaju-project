import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.metrics import classification_report, accuracy_score, hamming_loss
import joblib 
import datetime 

# --- File Naming ---
# Generate a timestamp string (e.g., '20251110_172100')
timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

# Define file names using the timestamp for better traceability
MODEL_FILENAME = f'models/multi_label_classifier_{timestamp}.joblib'
VECTORIZER_FILENAME = f'models/tfidf_vectorizer_{timestamp}.joblib'
# -------------------

# 1. Load the Labeled Data
try:
    df = pd.read_excel("data/processed/silaju_train_labeled_300.xlsx")
except FileNotFoundError:
    print("Error: silaju_train_labeled_300.xlsx not found. Please ensure the path is correct.")
    exit()

# 2. Define Features (X) and Target Labels (Y)
X = df['description'].fillna('') # Input text features
LABEL_COLUMNS = ['is_creative', 'is_enthusiast', 'is_business', 'is_ecomm', 'is_policy']
Y = df[LABEL_COLUMNS].astype(int) # Ensure labels are integers (0 or 1)

print(f"Total samples found: {len(X)}")
print("\nClass Distribution:")
print(Y.sum().to_markdown(numalign="left", stralign="left"))

# 3. Split the Data
X_train, X_test, Y_train, Y_test = train_test_split(
    X, Y, test_size=0.2, random_state=42, shuffle=True
)

# 4. Feature Engineering: Convert Text to Numbers (TF-IDF)
vectorizer = TfidfVectorizer(stop_words='english', max_features=2000)
X_train_vectorized = vectorizer.fit_transform(X_train)
X_test_vectorized = vectorizer.transform(X_test)

print(f"\nTraining set size: {X_train.shape[0]} samples")
print(f"Testing set size: {X_test.shape[0]} samples")


# 5. Train the Model (Multi-Label Logistic Regression using OneVsRest)
# OneVsRestClassifier is used to wrap the base estimator for multi-label support.
base_estimator = LogisticRegression(solver='liblinear', random_state=42)
multi_target_classifier = OneVsRestClassifier(base_estimator)

# Train the model
multi_target_classifier.fit(X_train_vectorized, Y_train)

# 6. Evaluate the Model
Y_pred = multi_target_classifier.predict(X_test_vectorized)

# Calculate the new metrics
subset_acc = accuracy_score(Y_test, Y_pred)
hamming_loss_score = hamming_loss(Y_test, Y_pred)

print("\n=======================================================")
print("✅ Baseline Model Training & Evaluation Complete (OneVsRestClassifier)")
print("=======================================================\n")

# Print the specialized multi-label metrics
print(f"Subset Accuracy (Exact Match): {subset_acc:.4f}")
print(f"Hamming Loss (Error Rate per Label): {hamming_loss_score:.4f}")

# Print the per-label classification report
print("\n--- Per-Label Classification Report ---\n")
print(classification_report(Y_test, Y_pred, target_names=LABEL_COLUMNS, zero_division=0))

# 7. SAVE THE TRAINED MODEL AND VECTORIZER <--- UPDATED STEP
joblib.dump(multi_target_classifier, MODEL_FILENAME)
joblib.dump(vectorizer, VECTORIZER_FILENAME)

print(f"\n✅ Model saved to: {MODEL_FILENAME}")
print(f"✅ Vectorizer saved to: {VECTORIZER_FILENAME}")

