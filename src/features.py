"""Définition des 20 variables du jeu Statlog German Credit (UCI).

L'ordre des colonnes est celui du fichier `german.data` (séparateurs : espaces).
Les variables catégorielles utilisent les codes Axx d'origine du jeu de données.
"""

COLUMNS = [
    "status_checking_account",
    "duration_months",
    "credit_history",
    "purpose",
    "credit_amount",
    "savings_account",
    "employment_since",
    "installment_rate",
    "personal_status_sex",
    "other_debtors",
    "residence_since",
    "property",
    "age",
    "other_installment_plans",
    "housing",
    "num_existing_credits",
    "job",
    "num_dependents",
    "telephone",
    "foreign_worker",
]

NUMERIC_COLUMNS = [
    "duration_months",
    "credit_amount",
    "installment_rate",
    "residence_since",
    "age",
    "num_existing_credits",
    "num_dependents",
]

CATEGORICAL_COLUMNS = [c for c in COLUMNS if c not in NUMERIC_COLUMNS]

# Valeurs autorisées (codes du jeu de données) — utilisées pour valider l'entrée.
CATEGORICAL_VALUES = {
    "status_checking_account": ["A11", "A12", "A13", "A14"],
    "credit_history": ["A30", "A31", "A32", "A33", "A34"],
    "purpose": [f"A4{i}" for i in range(0, 10)],
    "savings_account": ["A61", "A62", "A63", "A64", "A65"],
    "employment_since": ["A71", "A72", "A73", "A74", "A75"],
    "personal_status_sex": ["A91", "A92", "A93", "A94", "A95"],
    "other_debtors": ["A101", "A102", "A103"],
    "property": ["A121", "A122", "A123", "A124"],
    "other_installment_plans": ["A141", "A142", "A143"],
    "housing": ["A151", "A152", "A153"],
    "job": ["A171", "A172", "A173", "A174"],
    "telephone": ["A191", "A192"],
    "foreign_worker": ["A201", "A202"],
}
