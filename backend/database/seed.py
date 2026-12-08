"""Idempotent database seeding with rich subjects, topics, quizzes, and demo student data."""

from datetime import date, datetime, timedelta, timezone
import json

from backend.database.db import db
from backend.models import (
    LearningPath,
    LearningPathStep,
    Question,
    Quiz,
    QuizAttempt,
    Recommendation,
    StudySession,
    Subject,
    Topic,
    TopicProgress,
    User,
)


CURRICULUM_DATA = [
    {
        "name": "Python & Algorithms",
        "slug": "python-algorithms",
        "description": "Master Pythonic problem solving, data structures, recursion, and algorithmic complexity.",
        "category": "Computer Science",
        "difficulty_level": "intermediate",
        "icon": "code-2",
        "accent_color": "#6366f1",
        "topics": [
            {
                "title": "Python Data Structures & Comprehensions",
                "slug": "python-data-structures",
                "description": "Lists, tuples, sets, dictionaries, and expressive comprehension patterns.",
                "difficulty": "beginner",
                "order_index": 1,
                "estimated_minutes": 40,
                "resource_summary": "Compare O(1) dictionary/set lookups against O(n) list scans and practice nested comprehensions.",
                "key_concepts": ["Lists & Tuples", "Hash Maps (dict)", "Sets", "List Comprehensions", "Time Complexity"],
            },
            {
                "title": "Recursion & Divide and Conquer",
                "slug": "recursion-divide-conquer",
                "description": "Base cases, call stacks, memoization, merge sort, and binary search.",
                "difficulty": "intermediate",
                "order_index": 2,
                "estimated_minutes": 55,
                "resource_summary": "Break complex problems into smaller subproblems and eliminate redundant work using memoization.",
                "key_concepts": ["Base Case", "Call Stack", "Binary Search", "Merge Sort", "Memoization"],
            },
            {
                "title": "Trees, Graphs & Traversals",
                "slug": "trees-graphs-traversals",
                "description": "BFS, DFS, shortest paths, and adjacency representations in Python.",
                "difficulty": "advanced",
                "order_index": 3,
                "estimated_minutes": 70,
                "resource_summary": "Implement Breadth-First Search with collections.deque and Depth-First Search recursively.",
                "key_concepts": ["BFS", "DFS", "Adjacency List", "Cycle Detection", "Topological Sort"],
            },
            {
                "title": "Dynamic Programming Foundations",
                "slug": "dynamic-programming",
                "description": "Overlapping subproblems, bottom-up tabulation, and state transitions.",
                "difficulty": "advanced",
                "order_index": 4,
                "estimated_minutes": 75,
                "resource_summary": "Identify DP states and transitions for knapsack, coin change, and longest subsequence problems.",
                "key_concepts": ["State Definition", "Tabulation", "Optimal Substructure", "Space Optimization", "Memoized Recursion"],
            },
            {
                "title": "Variables and Data Types",
                "slug": "variables-and-data-types",
                "description": "Dynamic typing, integers, floats, booleans, NoneType, and type conversion in Python.",
                "difficulty": "beginner",
                "order_index": 5,
                "estimated_minutes": 30,
                "resource_summary": "Inspect runtime types with type() and isinstance() and safely convert between int, float, str, and bool.",
                "key_concepts": ["Dynamic Typing", "int and float", "Boolean Logic", "NoneType", "Type Casting (int/str/float)"],
            },
            {
                "title": "Operators",
                "slug": "python-operators",
                "description": "Arithmetic, comparison, logical, assignment, membership, and identity operators.",
                "difficulty": "beginner",
                "order_index": 6,
                "estimated_minutes": 30,
                "resource_summary": "Distinguish == value equality from is object identity and apply floor division (//) and modulo (%).",
                "key_concepts": ["Arithmetic Operators (//, %, **)", "Comparison Operators", "Logical Operators (and, or, not)", "Membership (in / not in)", "Identity (is / is not)"],
            },
            {
                "title": "Conditional Statements",
                "slug": "conditional-statements",
                "description": "Control flow branching using if, elif, else, truthiness, and ternary expressions.",
                "difficulty": "beginner",
                "order_index": 7,
                "estimated_minutes": 35,
                "resource_summary": "Write readable guard clauses, handle truthy/falsy values cleanly, and avoid deeply nested conditionals.",
                "key_concepts": ["if / elif / else", "Truthy and Falsy Values", "Nested Conditionals", "Ternary Conditional Expression", "Guard Clauses"],
            },
            {
                "title": "Loops",
                "slug": "python-loops",
                "description": "Iteration with for/while loops, range(), enumerate(), zip(), break, and continue.",
                "difficulty": "beginner",
                "order_index": 8,
                "estimated_minutes": 40,
                "resource_summary": "Iterate cleanly using enumerate() and zip() instead of manual index counters and prevent infinite while loops.",
                "key_concepts": ["for Loop Iteration", "while Loop & Termination", "range() Function", "enumerate() and zip()", "break, continue & loop else"],
            },
            {
                "title": "Functions",
                "slug": "python-functions",
                "description": "Function definitions, parameters, default arguments, *args/**kwargs, scope, and lambdas.",
                "difficulty": "beginner",
                "order_index": 9,
                "estimated_minutes": 45,
                "resource_summary": "Avoid mutable default argument pitfalls and understand LEGB variable scope and pure return values.",
                "key_concepts": ["def & return Values", "Positional & Keyword Arguments", "*args and **kwargs", "LEGB Variable Scope", "Lambda Expressions"],
            },
            {
                "title": "Strings",
                "slug": "python-strings",
                "description": "Immutable string sequences, slicing, f-strings, formatting, and built-in string methods.",
                "difficulty": "beginner",
                "order_index": 10,
                "estimated_minutes": 35,
                "resource_summary": "Master slice indexing [start:stop:step], split()/join(), strip(), and readable f-string formatting.",
                "key_concepts": ["String Immutability", "String Slicing", "f-string Formatting", "split() and join()", "Case & Whitespace Methods"],
            },
            {
                "title": "Lists and Tuples",
                "slug": "lists-and-tuples",
                "description": "Mutable lists vs immutable tuples, indexing, slicing, unpacking, and sequence operations.",
                "difficulty": "beginner",
                "order_index": 11,
                "estimated_minutes": 40,
                "resource_summary": "Choose tuples for fixed records or dict keys and lists for dynamic collections with append/pop/sort.",
                "key_concepts": ["Mutable Lists", "Immutable Tuples", "Sequence Unpacking", "Shallow vs Deep Copy", "append(), extend(), pop()"],
            },
            {
                "title": "Sets and Dictionaries",
                "slug": "sets-and-dictionaries",
                "description": "Hash-based collections, set algebra, dictionary key-value lookups, and safe .get() access.",
                "difficulty": "intermediate",
                "order_index": 12,
                "estimated_minutes": 45,
                "resource_summary": "Use sets for deduplication and union/intersection math, and dicts with .get() or defaultdict for frequency maps.",
                "key_concepts": ["Hashable Keys", "dict.get() & items()", "Set Union & Intersection", "Deduplication with Sets", "collections.defaultdict / Counter"],
            },
            {
                "title": "List and Dictionary Comprehensions",
                "slug": "list-dict-comprehensions",
                "description": "Concise Pythonic expressions for transforming and filtering lists, sets, and dictionaries.",
                "difficulty": "intermediate",
                "order_index": 13,
                "estimated_minutes": 40,
                "resource_summary": "Write single-pass filter/transform comprehensions and know when a generator expression saves memory.",
                "key_concepts": ["List Comprehension Syntax", "Conditional Filtering in Comprehensions", "Dictionary Comprehensions", "Set Comprehensions", "Generator Expressions"],
            },
            {
                "title": "Exception Handling",
                "slug": "exception-handling",
                "description": "Handling runtime errors safely with try, except, else, finally, raise, and custom exceptions.",
                "difficulty": "intermediate",
                "order_index": 14,
                "estimated_minutes": 40,
                "resource_summary": "Catch specific exception classes rather than bare except and release resources reliably in finally blocks.",
                "key_concepts": ["try / except Blocks", "else and finally Clauses", "Raising Exceptions (raise)", "Built-in Exception Hierarchy", "Custom Exception Classes"],
            },
            {
                "title": "File Handling",
                "slug": "file-handling",
                "description": "Reading and writing text, CSV, and JSON files safely using context managers (with open).",
                "difficulty": "intermediate",
                "order_index": 15,
                "estimated_minutes": 40,
                "resource_summary": "Always open files via `with open(..., encoding='utf-8')` and use pathlib.Path for cross-platform paths.",
                "key_concepts": ["Context Managers (with open)", "File Modes (r, w, a, rb)", "JSON & CSV Serialization", "pathlib.Path Operations", "UTF-8 Encoding"],
            },
            {
                "title": "Object-Oriented Programming",
                "slug": "object-oriented-programming",
                "description": "Classes, instances, __init__, encapsulation, inheritance, polymorphism, and dunder methods.",
                "difficulty": "intermediate",
                "order_index": 16,
                "estimated_minutes": 60,
                "resource_summary": "Model domain entities cleanly with classes, super(), @property getters, and __repr__ methods.",
                "key_concepts": ["Classes & __init__ Constructors", "Instance vs Class Attributes", "Inheritance & super()", "Encapsulation & @property", "Polymorphism & Dunder Methods"],
            },
            {
                "title": "Modules and Packages",
                "slug": "modules-and-packages",
                "description": "Organizing reusable Python code with imports, __init__.py packages, __name__ == '__main__', and venv.",
                "difficulty": "intermediate",
                "order_index": 17,
                "estimated_minutes": 35,
                "resource_summary": "Structure multi-file apps cleanly with absolute imports, virtual environments, and __main__ entry guards.",
                "key_concepts": ["import & from ... import", "Packages & __init__.py", "__name__ == '__main__' Guard", "Python Standard Library", "Virtual Environments (venv) & pip"],
            },
            {
                "title": "Recursion",
                "slug": "python-recursion",
                "description": "Self-referential problem solving, base cases, recursive call stacks, and tree traversal intuition.",
                "difficulty": "intermediate",
                "order_index": 18,
                "estimated_minutes": 45,
                "resource_summary": "Verify every recursive function reduces the problem toward a reachable base case without exceeding recursion limits.",
                "key_concepts": ["Reachable Base Case", "Recursive Step", "Call Stack Frames", "RecursionError & Depth Limit", "Recursive Memoization"],
            },
            {
                "title": "Searching and Sorting",
                "slug": "searching-and-sorting",
                "description": "Linear search, binary search, merge sort, quicksort, and Python's Timsort (sorted / .sort).",
                "difficulty": "intermediate",
                "order_index": 19,
                "estimated_minutes": 55,
                "resource_summary": "Use bisect/binary search on sorted data and custom key= functions with Python's stable Timsort.",
                "key_concepts": ["Linear vs Binary Search", "Merge Sort (Divide & Conquer)", "Quicksort & Pivot Partitioning", "Timsort (sorted / list.sort)", "Custom Sort Keys & Stability"],
            },
            {
                "title": "Time and Space Complexity",
                "slug": "time-and-space-complexity",
                "description": "Big-O asymptotic analysis, best/average/worst cases, and memory-vs-speed tradeoffs.",
                "difficulty": "advanced",
                "order_index": 20,
                "estimated_minutes": 50,
                "resource_summary": "Evaluate O(1), O(log n), O(n), O(n log n), and O(n^2) growth rates and auxiliary stack/heap space.",
                "key_concepts": ["Big-O Notation", "O(1) vs O(log n) vs O(n)", "O(n log n) vs O(n^2)", "Auxiliary Space Complexity", "Amortized Complexity"],
            },
        ],
    },
    {
        "name": "Data Science & ML",
        "slug": "data-science-ml",
        "description": "Build predictive models with Scikit-learn, feature engineering, and model evaluation.",
        "category": "Artificial Intelligence",
        "difficulty_level": "intermediate",
        "icon": "brain-circuit",
        "accent_color": "#ec4899",
        "topics": [
            {
                "title": "Exploratory Data Analysis & Preprocessing",
                "slug": "eda-preprocessing",
                "description": "Handling missing values, feature scaling, encoding, and outlier analysis.",
                "difficulty": "beginner",
                "order_index": 1,
                "estimated_minutes": 45,
                "resource_summary": "Clean datasets and prevent data leakage using Scikit-learn Pipeline and StandardScaler.",
                "key_concepts": ["Missing Values", "StandardScaler", "One-Hot Encoding", "Data Leakage"],
            },
            {
                "title": "Supervised Regression & Classification",
                "slug": "supervised-learning",
                "description": "Linear/Logistic Regression, Decision Trees, and Random Forests.",
                "difficulty": "intermediate",
                "order_index": 2,
                "estimated_minutes": 60,
                "resource_summary": "Understand bias-variance tradeoff and fit ensemble models using Scikit-learn.",
                "key_concepts": ["Linear Regression", "Logistic Regression", "Random Forest", "Bias-Variance Tradeoff"],
            },
            {
                "title": "Model Evaluation & Cross-Validation",
                "slug": "model-evaluation",
                "description": "Precision, recall, F1-score, ROC-AUC, and k-fold cross-validation.",
                "difficulty": "intermediate",
                "order_index": 3,
                "estimated_minutes": 50,
                "resource_summary": "Select the right metric for imbalanced classification and tune hyperparameters safely.",
                "key_concepts": ["Confusion Matrix", "F1 Score", "ROC-AUC", "K-Fold CV"],
            },
            {
                "title": "Unsupervised Clustering & PCA",
                "slug": "unsupervised-clustering",
                "description": "K-Means clustering, silhouette scores, and dimensionality reduction.",
                "difficulty": "advanced",
                "order_index": 4,
                "estimated_minutes": 65,
                "resource_summary": "Segment learner profiles using K-Means and visualize latent patterns with PCA.",
                "key_concepts": ["K-Means", "Elbow Method", "Silhouette Score", "PCA", "Centroid Convergence"],
            },
            {
                "title": "NumPy Arrays & Vectorization",
                "slug": "numpy-vectorization",
                "description": "Multidimensional ndarrays, broadcasting, vectorized math, and boolean masking.",
                "difficulty": "beginner",
                "order_index": 5,
                "estimated_minutes": 45,
                "resource_summary": "Replace slow Python loops with vectorized NumPy operations and understand array broadcasting shapes.",
                "key_concepts": ["ndarray Shapes & dtypes", "Array Broadcasting", "Vectorized Operations", "Boolean Mask Indexing", "Axis Aggregations"],
            },
            {
                "title": "Pandas DataFrames & Grouping",
                "slug": "pandas-dataframes",
                "description": "Tabular data manipulation, loc/iloc selection, groupby aggregations, and merging.",
                "difficulty": "beginner",
                "order_index": 6,
                "estimated_minutes": 50,
                "resource_summary": "Clean tabular datasets with dropna/fillna, summarize cohorts using groupby(), and join tables with merge().",
                "key_concepts": ["Series & DataFrame", "loc vs iloc Indexing", "groupby() Aggregations", "Merging & Joining", "Missing Value Imputation"],
            },
            {
                "title": "Feature Engineering & Selection",
                "slug": "feature-engineering",
                "description": "Creating domain features, polynomial interactions, TF-IDF text features, and variance filtering.",
                "difficulty": "intermediate",
                "order_index": 7,
                "estimated_minutes": 50,
                "resource_summary": "Transform raw text and dates into informative numerical features while preventing target leakage.",
                "key_concepts": ["TF-IDF Vectorization", "Polynomial Features", "Target Encoding Risks", "Feature Importance", "ColumnTransformer"],
            },
            {
                "title": "Decision Trees & Random Forests",
                "slug": "decision-trees-forests",
                "description": "Gini impurity, entropy splits, max_depth pruning, and bagging ensembles.",
                "difficulty": "intermediate",
                "order_index": 8,
                "estimated_minutes": 55,
                "resource_summary": "Control tree overfitting with max_depth/min_samples_leaf and reduce variance via Random Forest bagging.",
                "key_concepts": ["Gini Impurity & Entropy", "Tree Depth Pruning", "Bootstrap Aggregating (Bagging)", "Out-of-Bag Error", "Feature Split Importance"],
            },
            {
                "title": "Gradient Boosting & Hyperparameter Tuning",
                "slug": "gradient-boosting-tuning",
                "description": "Sequential residual learning, learning rate shrinkage, GridSearchCV, and RandomizedSearchCV.",
                "difficulty": "advanced",
                "order_index": 9,
                "estimated_minutes": 65,
                "resource_summary": "Balance n_estimators and learning_rate in boosting models and tune parameters inside cross-validation.",
                "key_concepts": ["Sequential Residual Boosting", "Learning Rate Shrinkage", "GridSearchCV", "RandomizedSearchCV", "Early Stopping"],
            },
            {
                "title": "Time Series & Forecasting Basics",
                "slug": "time-series-forecasting",
                "description": "Trend/seasonality decomposition, lag features, rolling windows, and chronological splits.",
                "difficulty": "advanced",
                "order_index": 10,
                "estimated_minutes": 55,
                "resource_summary": "Use time-ordered validation splits instead of random shuffling when forecasting sequential metrics.",
                "key_concepts": ["Chronological Train-Test Split", "Lag & Rolling Features", "Trend & Seasonality", "Mean Absolute Error (MAE)", "Autocorrelation"],
            },
        ],
    },
    {
        "name": "Web Engineering",
        "slug": "web-engineering",
        "description": "Architect responsive frontends, REST APIs, authentication, and secure web backends.",
        "category": "Software Engineering",
        "difficulty_level": "beginner",
        "icon": "globe",
        "accent_color": "#06b6d4",
        "topics": [
            {
                "title": "Modern HTML5 & CSS3 Grid/Flexbox",
                "slug": "html5-css3-layout",
                "description": "Semantic markup, responsive layouts, CSS custom properties, and accessibility.",
                "difficulty": "beginner",
                "order_index": 1,
                "estimated_minutes": 40,
                "resource_summary": "Create adaptive SaaS layouts using CSS Grid, Flexbox, and theme variables.",
                "key_concepts": ["Semantic HTML", "CSS Grid", "Flexbox", "CSS Variables", "ARIA"],
            },
            {
                "title": "JavaScript Async & DOM Architecture",
                "slug": "js-async-dom",
                "description": "Fetch API, Promises, async/await, event delegation, and state updates.",
                "difficulty": "intermediate",
                "order_index": 2,
                "estimated_minutes": 50,
                "resource_summary": "Connect dynamic UI components to JSON REST endpoints cleanly without page reloads.",
                "key_concepts": ["Promises", "Async/Await", "Fetch API", "Event Delegation"],
            },
            {
                "title": "RESTful APIs with Python Flask",
                "slug": "flask-rest-apis",
                "description": "Blueprints, request validation, HTTP status codes, and JSON serialization.",
                "difficulty": "intermediate",
                "order_index": 3,
                "estimated_minutes": 55,
                "resource_summary": "Design modular Flask Blueprints with clear error handling and clean HTTP semantics.",
                "key_concepts": ["Flask Blueprints", "HTTP Status Codes", "JSON APIs", "Input Validation"],
            },
            {
                "title": "Web Authentication & Session Security",
                "slug": "web-auth-security",
                "description": "Password hashing, session cookies, CSRF awareness, and authorization checks.",
                "difficulty": "advanced",
                "order_index": 4,
                "estimated_minutes": 60,
                "resource_summary": "Protect student routes with salted password hashes and HTTPOnly session cookies.",
                "key_concepts": ["Werkzeug Hashing", "HTTPOnly Cookies", "Session Management", "RBAC", "SameSite Cookie Policy"],
            },
            {
                "title": "HTTP Lifecycle, Headers & Status Codes",
                "slug": "http-lifecycle-status",
                "description": "Request/response cycle, HTTP methods (GET/POST/PATCH/DELETE), headers, and status codes.",
                "difficulty": "beginner",
                "order_index": 5,
                "estimated_minutes": 35,
                "resource_summary": "Return accurate 200, 201, 400, 401, 403, 404, and 409 codes and control caching with Cache-Control headers.",
                "key_concepts": ["HTTP Methods & Idempotency", "Status Codes (2xx/4xx/5xx)", "Content-Type & JSON Headers", "Cache-Control: no-store", "CORS Fundamentals"],
            },
            {
                "title": "Forms, Validation & Client State",
                "slug": "forms-validation-state",
                "description": "Client-side validation, server-side sanitization, error envelopes, and optimistic UI updates.",
                "difficulty": "beginner",
                "order_index": 6,
                "estimated_minutes": 40,
                "resource_summary": "Validate inputs on both client and server and render field-level error feedback without losing user input.",
                "key_concepts": ["Server-Side Validation", "Inline Field Errors", "XSS Output Escaping", "Loading & Disabled States", "Toast Notifications"],
            },
            {
                "title": "SQLite & SQLAlchemy ORM Integration",
                "slug": "sqlalchemy-orm-integration",
                "description": "Application factory DB binding, model relationships, migrations, and cascade rules.",
                "difficulty": "intermediate",
                "order_index": 7,
                "estimated_minutes": 55,
                "resource_summary": "Connect Flask Blueprints to SQLite models cleanly using Session.get(), transactions, and foreign-key cascades.",
                "key_concepts": ["SQLAlchemy Models", "One-to-Many Relationships", "Cascade Deletes", "Session Commit & Rollback", "Non-Destructive Migrations"],
            },
            {
                "title": "Responsive Design & Accessibility",
                "slug": "responsive-accessibility",
                "description": "Mobile-first breakpoints, semantic landmarks, keyboard navigation, and contrast ratios.",
                "difficulty": "beginner",
                "order_index": 8,
                "estimated_minutes": 45,
                "resource_summary": "Build fluid layouts across desktop, tablet, and mobile viewports with readable contrast in Dark and Light modes.",
                "key_concepts": ["Media Queries & Breakpoints", "Semantic HTML Landmarks", "Keyboard & Escape Focus", "ARIA Attributes", "WCAG Color Contrast"],
            },
            {
                "title": "Browser Storage & Theme Persistence",
                "slug": "browser-storage-themes",
                "description": "Using localStorage, CSS custom properties, and custom events for zero-flicker Dark/Light themes.",
                "difficulty": "intermediate",
                "order_index": 9,
                "estimated_minutes": 35,
                "resource_summary": "Persist theme state in localStorage before initial paint and re-theme Chart.js instances via CustomEvents.",
                "key_concepts": ["localStorage Persistence", "CSS Custom Properties", "FOUC Prevention", "prefers-color-scheme", "Custom DOM Events"],
            },
            {
                "title": "Testing Flask APIs with Pytest",
                "slug": "testing-flask-pytest",
                "description": "Isolated in-memory test fixtures, Flask test_client, auth isolation tests, and assertions.",
                "difficulty": "advanced",
                "order_index": 10,
                "estimated_minutes": 50,
                "resource_summary": "Write repeatable integration tests using isolated :memory: SQLite fixtures to verify privacy and status codes.",
                "key_concepts": ["Pytest Fixtures", "Flask test_client()", "In-Memory SQLite Testing", "Authorization & 403 Tests", "Monkeypatching External APIs"],
            },
        ],
    },
    {
        "name": "Mathematics & Linear Algebra",
        "slug": "mathematics-linear-algebra",
        "description": "Strengthen vectors, matrices, probability, and calculus intuition behind AI.",
        "category": "Mathematics",
        "difficulty_level": "intermediate",
        "icon": "sigma",
        "accent_color": "#f59e0b",
        "topics": [
            {
                "title": "Vectors, Dot Products & Norms",
                "slug": "vectors-dot-products",
                "description": "Geometric intuition, cosine similarity, L1/L2 norms, and projections.",
                "difficulty": "beginner",
                "order_index": 1,
                "estimated_minutes": 45,
                "resource_summary": "Use cosine similarity and Euclidean distance to measure similarity in ML feature spaces.",
                "key_concepts": ["Dot Product", "Cosine Similarity", "L1 & L2 Norms", "Orthogonality"],
            },
            {
                "title": "Matrix Transformations & Eigenvalues",
                "slug": "matrices-eigenvalues",
                "description": "Matrix multiplication, inverses, determinants, and eigendecomposition.",
                "difficulty": "intermediate",
                "order_index": 2,
                "estimated_minutes": 60,
                "resource_summary": "Interpret matrices as linear transformations and connect eigenvalues to PCA variance.",
                "key_concepts": ["Matrix Multiplication", "Determinant", "Eigenvalues", "Eigenvectors"],
            },
            {
                "title": "Probability & Bayes' Theorem",
                "slug": "probability-bayes",
                "description": "Conditional probability, distributions, expectation, and Bayesian updating.",
                "difficulty": "intermediate",
                "order_index": 3,
                "estimated_minutes": 50,
                "resource_summary": "Apply Bayes' rule to update mastery beliefs after each quiz submission.",
                "key_concepts": ["Conditional Probability", "Bayes Theorem", "Normal Distribution", "Variance"],
            },
            {
                "title": "Gradients & Optimization Calculus",
                "slug": "gradients-optimization",
                "description": "Partial derivatives, chain rule, and gradient descent convergence.",
                "difficulty": "advanced",
                "order_index": 4,
                "estimated_minutes": 65,
                "resource_summary": "Trace how learning rate affects gradient descent steps on convex and non-convex losses.",
                "key_concepts": ["Partial Derivatives", "Gradient Vector", "Chain Rule", "Gradient Descent", "Convexity & Local Minima"],
            },
            {
                "title": "Systems of Linear Equations & Rank",
                "slug": "linear-systems-rank",
                "description": "Gaussian elimination, matrix rank, linear independence, and least-squares solutions.",
                "difficulty": "intermediate",
                "order_index": 5,
                "estimated_minutes": 50,
                "resource_summary": "Determine whether linear systems have unique, infinite, or least-squares approximate solutions.",
                "key_concepts": ["Gaussian Elimination", "Linear Independence", "Matrix Rank", "Column Space", "Ordinary Least Squares"],
            },
            {
                "title": "Orthogonality & Projections",
                "slug": "orthogonality-projections",
                "description": "Orthogonal bases, vector projections, Gram-Schmidt process, and orthonormal matrices.",
                "difficulty": "intermediate",
                "order_index": 6,
                "estimated_minutes": 55,
                "resource_summary": "Project vectors onto subspaces and understand why orthonormal bases simplify covariance calculations.",
                "key_concepts": ["Orthogonal Vectors", "Vector Projection Formula", "Orthonormal Matrices", "Gram-Schmidt Process", "Subspace Decomposition"],
            },
            {
                "title": "Descriptive Statistics & Distributions",
                "slug": "descriptive-statistics",
                "description": "Mean, median, standard deviation, quartiles, skewness, and probability distributions.",
                "difficulty": "beginner",
                "order_index": 7,
                "estimated_minutes": 40,
                "resource_summary": "Compare mean vs median under skewed data and standardize scores using Z-scores.",
                "key_concepts": ["Mean vs Median", "Standard Deviation & Variance", "Interquartile Range (IQR)", "Z-Score Standardization", "Normal & Binomial Distributions"],
            },
            {
                "title": "Correlation, Covariance & Hypothesis Testing",
                "slug": "correlation-hypothesis-testing",
                "description": "Pearson correlation, covariance matrices, p-values, confidence intervals, and A/B testing.",
                "difficulty": "intermediate",
                "order_index": 8,
                "estimated_minutes": 50,
                "resource_summary": "Distinguish correlation from causation and interpret confidence intervals and Type I/II errors.",
                "key_concepts": ["Pearson Correlation", "Covariance Matrix", "Null Hypothesis & p-value", "Confidence Intervals", "Type I vs Type II Errors"],
            },
            {
                "title": "Single-Variable Calculus & Chain Rule",
                "slug": "single-variable-calculus",
                "description": "Limits, derivatives, rates of change, maxima/minima, and composite function differentiation.",
                "difficulty": "beginner",
                "order_index": 9,
                "estimated_minutes": 45,
                "resource_summary": "Find stationary points where f'(x) = 0 and apply the chain rule step by step.",
                "key_concepts": ["Derivatives & Slope", "Product & Quotient Rules", "Chain Rule Composition", "Critical Points", "Definite Integrals"],
            },
            {
                "title": "Discrete Math & Combinatorics",
                "slug": "discrete-math-combinatorics",
                "description": "Set theory, permutations, combinations, pigeonhole principle, and graph counting.",
                "difficulty": "intermediate",
                "order_index": 10,
                "estimated_minutes": 45,
                "resource_summary": "Count ordered permutations vs unordered combinations and apply set cardinality principles.",
                "key_concepts": ["Set Operations", "Permutations (nPr)", "Combinations (nCr)", "Pigeonhole Principle", "Propositional Logic"],
            },
        ],
    },
    {
        "name": "Database Systems & SQL",
        "slug": "database-systems-sql",
        "description": "Design normalized relational schemas, write analytical SQL queries, and tune indexes.",
        "category": "Data Engineering",
        "difficulty_level": "beginner",
        "icon": "database",
        "accent_color": "#10b981",
        "topics": [
            {
                "title": "Relational Modeling & Normalization",
                "slug": "relational-normalization",
                "description": "Primary/foreign keys, 1NF-3NF, and avoiding update anomalies.",
                "difficulty": "beginner",
                "order_index": 1,
                "estimated_minutes": 40,
                "resource_summary": "Design clean one-to-many and many-to-many schemas for scalable applications.",
                "key_concepts": ["Primary Key", "Foreign Key", "3NF", "Entity Relationships"],
            },
            {
                "title": "SQL Joins & Aggregations",
                "slug": "sql-joins-aggregations",
                "description": "INNER/LEFT JOINs, GROUP BY, HAVING, and multi-table analytics.",
                "difficulty": "intermediate",
                "order_index": 2,
                "estimated_minutes": 50,
                "resource_summary": "Combine student quiz attempt records with subject metadata using efficient joins.",
                "key_concepts": ["INNER JOIN", "LEFT JOIN", "GROUP BY", "HAVING"],
            },
            {
                "title": "Indexing & Query Optimization",
                "slug": "indexing-optimization",
                "description": "B-Tree indexes, query plans, composite keys, and N+1 avoidance.",
                "difficulty": "intermediate",
                "order_index": 3,
                "estimated_minutes": 55,
                "resource_summary": "Use EXPLAIN QUERY PLAN in SQLite to spot full table scans and add targeted indexes.",
                "key_concepts": ["B-Tree Index", "Query Plan", "Composite Index", "N+1 Problem"],
            },
            {
                "title": "Transactions & ACID Guarantees",
                "slug": "transactions-acid",
                "description": "Atomicity, isolation, commit/rollback, and concurrency safety.",
                "difficulty": "advanced",
                "order_index": 4,
                "estimated_minutes": 50,
                "resource_summary": "Ensure multi-step database updates either commit completely or roll back cleanly.",
                "key_concepts": ["ACID", "Commit & Rollback", "Isolation Levels", "Deadlocks", "Write-Ahead Logging"],
            },
            {
                "title": "SQL Filtering, Sorting & Aggregations",
                "slug": "sql-filtering-aggregations",
                "description": "SELECT, WHERE, ORDER BY, LIMIT, DISTINCT, COUNT/SUM/AVG, and NULL handling.",
                "difficulty": "beginner",
                "order_index": 5,
                "estimated_minutes": 35,
                "resource_summary": "Filter rows cleanly with BETWEEN, IN, LIKE, and IS NULL before aggregating metrics.",
                "key_concepts": ["WHERE & Logical Filters", "ORDER BY & LIMIT", "Aggregate Functions (COUNT/AVG)", "IS NULL vs = NULL", "DISTINCT Values"],
            },
            {
                "title": "Subqueries & Common Table Expressions (CTEs)",
                "slug": "subqueries-and-ctes",
                "description": "Nested scalar/table subqueries, EXISTS, and readable WITH CTE pipelines.",
                "difficulty": "intermediate",
                "order_index": 6,
                "estimated_minutes": 45,
                "resource_summary": "Refactor complex nested subqueries into modular WITH CTEs for multi-step student analytics.",
                "key_concepts": ["Scalar & Correlated Subqueries", "WITH CTE Syntax", "EXISTS vs IN", "Derived Tables", "Recursive CTEs"],
            },
            {
                "title": "Window Functions & Analytics",
                "slug": "window-functions-analytics",
                "description": "OVER(), PARTITION BY, ROW_NUMBER(), RANK(), running totals, and LAG/LEAD comparisons.",
                "difficulty": "advanced",
                "order_index": 7,
                "estimated_minutes": 55,
                "resource_summary": "Compute per-subject rankings and rolling score averages without collapsing individual attempt rows.",
                "key_concepts": ["OVER (PARTITION BY ...)", "ROW_NUMBER vs RANK", "LAG() and LEAD()", "Running Totals", "Window Frames"],
            },
            {
                "title": "Constraints, Views & Triggers",
                "slug": "constraints-views-triggers",
                "description": "UNIQUE, CHECK, NOT NULL, FOREIGN KEY constraints, virtual views, and automated triggers.",
                "difficulty": "intermediate",
                "order_index": 8,
                "estimated_minutes": 40,
                "resource_summary": "Enforce data integrity inside the schema itself using CHECK constraints and composite UNIQUE keys.",
                "key_concepts": ["UNIQUE & Composite Keys", "CHECK & NOT NULL", "ON DELETE CASCADE / SET NULL", "SQL Views", "Database Triggers"],
            },
            {
                "title": "SQLite Schema Design & Migrations",
                "slug": "sqlite-schema-migrations",
                "description": "SQLite storage classes, PRAGMA foreign_keys, non-destructive ALTER TABLE, and backups.",
                "difficulty": "intermediate",
                "order_index": 9,
                "estimated_minutes": 45,
                "resource_summary": "Inspect table columns with PRAGMA table_info and apply non-destructive schema evolutions safely.",
                "key_concepts": ["SQLite Storage Classes", "PRAGMA foreign_keys=ON", "PRAGMA table_info()", "Non-Destructive ALTER TABLE", "Schema Versioning"],
            },
            {
                "title": "Query Performance & EXPLAIN Plans",
                "slug": "query-performance-explain",
                "description": "Reading EXPLAIN QUERY PLAN, avoiding full table scans, covering indexes, and pagination.",
                "difficulty": "advanced",
                "order_index": 10,
                "estimated_minutes": 50,
                "resource_summary": "Compare SCAN vs SEARCH in EXPLAIN QUERY PLAN and design left-prefix composite indexes.",
                "key_concepts": ["EXPLAIN QUERY PLAN", "Full Table Scan vs Index Search", "Covering Indexes", "Composite Index Column Order", "Keyset Pagination"],
            },
        ],
    },
]


QUIZ_DATA = [
    {
        "subject_slug": "python-algorithms",
        "topic_slug": "python-data-structures",
        "title": "Python Data Structures Mastery Check",
        "description": "Test your fluency with dictionaries, sets, time complexity, and Python comprehensions.",
        "difficulty": "beginner",
        "time_limit_minutes": 10,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "What is the average time complexity of checking membership (`x in container`) for a Python `set`?",
                "option_a": "O(n)",
                "option_b": "O(log n)",
                "option_c": "O(1)",
                "option_d": "O(n log n)",
                "correct_option": "C",
                "explanation": "Python sets use hash tables under the hood, providing O(1) average-case lookup.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "Which Python data structure preserves insertion order (Python 3.7+) and maps unique keys to values?",
                "option_a": "list",
                "option_b": "dict",
                "option_c": "set",
                "option_d": "frozenset",
                "correct_option": "B",
                "explanation": "Dictionaries (`dict`) map unique hashable keys to values and guarantee insertion order since Python 3.7.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "What does `[x**2 for x in range(4) if x % 2 == 1]` evaluate to?",
                "option_a": "[1, 9]",
                "option_b": "[0, 1, 4, 9]",
                "option_c": "[1, 3]",
                "option_d": "[0, 4]",
                "correct_option": "A",
                "explanation": "From `range(4)` (0, 1, 2, 3), only odd values 1 and 3 pass the filter; squaring them yields [1, 9].",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "Why are tuples valid dictionary keys while lists are not?",
                "option_a": "Tuples take less disk space",
                "option_b": "Tuples of hashable items are immutable and hashable",
                "option_c": "Lists cannot contain integers",
                "option_d": "Tuples are automatically sorted",
                "correct_option": "B",
                "explanation": "Dictionary keys must be hashable; immutable tuples containing hashable elements support `__hash__()`.",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "Which operation removes and returns an arbitrary element or raises `KeyError` if a `set` is empty?",
                "option_a": "set.discard()",
                "option_b": "set.clear()",
                "option_c": "set.pop()",
                "option_d": "set.update()",
                "correct_option": "C",
                "explanation": "`set.pop()` removes and returns an element from the set and raises `KeyError` when empty.",
                "difficulty_weight": 1.1,
            },
        ],
    },
    {
        "subject_slug": "python-algorithms",
        "topic_slug": "trees-graphs-traversals",
        "title": "Algorithms, Recursion & Graph Traversals",
        "description": "Assess your understanding of recursion, BFS/DFS, and algorithmic efficiency.",
        "difficulty": "intermediate",
        "time_limit_minutes": 12,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "Which data structure is primarily used to implement Breadth-First Search (BFS) iteratively?",
                "option_a": "Stack",
                "option_b": "Queue (FIFO)",
                "option_c": "Binary Heap",
                "option_d": "Linked Set",
                "correct_option": "B",
                "explanation": "BFS explores vertices level by level using a FIFO queue such as `collections.deque`.",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "What is the worst-case time complexity of Binary Search on a sorted array of `n` items?",
                "option_a": "O(1)",
                "option_b": "O(n)",
                "option_c": "O(log n)",
                "option_d": "O(n^2)",
                "correct_option": "C",
                "explanation": "Each comparison halves the remaining search interval, giving O(log n) worst-case time.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "What happens if a recursive function lacks a reachable base case?",
                "option_a": "It returns None automatically",
                "option_b": "Python converts it to a loop",
                "option_c": "It raises RecursionError after exceeding stack depth",
                "option_d": "It runs in O(1) memory",
                "correct_option": "C",
                "explanation": "Unbounded recursion fills the call stack until Python raises `RecursionError`.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "What distinguishes Dynamic Programming from plain recursion?",
                "option_a": "DP avoids functions",
                "option_b": "DP caches/reuses solutions to overlapping subproblems",
                "option_c": "DP only works on strings",
                "option_d": "DP always runs in O(n) space",
                "correct_option": "B",
                "explanation": "Dynamic Programming stores subproblem results via memoization or tabulation so each state is solved once.",
                "difficulty_weight": 1.4,
            },
            {
                "question_text": "In an unweighted graph, which traversal guarantees finding the shortest path in number of edges?",
                "option_a": "Depth-First Search",
                "option_b": "Breadth-First Search",
                "option_c": "Post-order Traversal",
                "option_d": "Random Walk",
                "correct_option": "B",
                "explanation": "Because BFS visits nodes in non-decreasing order of distance from the source, the first visit is shortest.",
                "difficulty_weight": 1.3,
            },
        ],
    },
    {
        "subject_slug": "data-science-ml",
        "topic_slug": "eda-preprocessing",
        "title": "ML Preprocessing & Scikit-Learn Pipelines",
        "description": "Evaluate your knowledge of scaling, encoding, train/test splitting, and preventing data leakage.",
        "difficulty": "beginner",
        "time_limit_minutes": 10,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "Why should `StandardScaler().fit()` be called ONLY on the training set and not the combined dataset?",
                "option_a": "Test data cannot be scaled",
                "option_b": "Fitting on test data causes data leakage and optimistic bias",
                "option_c": "StandardScaler fails on large arrays",
                "option_d": "It doubles memory usage",
                "correct_option": "B",
                "explanation": "Computing mean and variance using test data leaks test distribution statistics into training.",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "Which Scikit-learn class chains preprocessing steps and an estimator into one reproducible object?",
                "option_a": "GridSearchCV",
                "option_b": "Pipeline",
                "option_c": "CrossValidator",
                "option_d": "FeatureSelector",
                "correct_option": "B",
                "explanation": "`sklearn.pipeline.Pipeline` applies transformers and estimators sequentially without leakage.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "Which encoding is best suited for nominal categorical features with no inherent ordering (e.g., subject category)?",
                "option_a": "One-Hot Encoding",
                "option_b": "Square-Root Scaling",
                "option_c": "Log Transformation",
                "option_d": "Polynomial Expansion",
                "correct_option": "A",
                "explanation": "One-Hot Encoding prevents models from assuming a false numerical rank between unordered categories.",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "Which Scikit-learn parameter in `train_test_split` preserves class proportions in classification tasks?",
                "option_a": "shuffle=False",
                "option_b": "stratify=y",
                "option_c": "random_state=0",
                "option_d": "copy=True",
                "correct_option": "B",
                "explanation": "`stratify=y` ensures train and test splits mirror the target label proportions.",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "Which transformer replaces missing numerical values with the column median or mean?",
                "option_a": "SimpleImputer",
                "option_b": "PCA",
                "option_c": "LabelBinarizer",
                "option_d": "KMeans",
                "correct_option": "A",
                "explanation": "`SimpleImputer` fills NaN values using strategies such as mean, median, or most_frequent.",
                "difficulty_weight": 1.0,
            },
        ],
    },
    {
        "subject_slug": "data-science-ml",
        "topic_slug": "model-evaluation",
        "title": "Model Evaluation & Clustering Analytics",
        "description": "Challenge yourself on F1-score, cross-validation, K-Means clustering, and PCA.",
        "difficulty": "intermediate",
        "time_limit_minutes": 12,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "When false negatives are costly (e.g., failing to flag an at-risk student), which metric should you prioritize?",
                "option_a": "Recall",
                "option_b": "Specificity only",
                "option_c": "Training accuracy",
                "option_d": "R-squared",
                "correct_option": "A",
                "explanation": "Recall measures the proportion of actual positives correctly identified, minimizing false negatives.",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "What is the F1 score?",
                "option_a": "Arithmetic mean of accuracy and loss",
                "option_b": "Harmonic mean of precision and recall",
                "option_c": "Difference between TPR and FPR",
                "option_d": "Sum of squared residuals",
                "correct_option": "B",
                "explanation": "F1 = 2 * (Precision * Recall) / (Precision + Recall), balancing both precision and recall.",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "Which metric evaluates K-Means cluster cohesion vs. separation without ground-truth labels?",
                "option_a": "Silhouette Score",
                "option_b": "Log Loss",
                "option_c": "Mean Absolute Error",
                "option_d": "ROC-AUC",
                "correct_option": "A",
                "explanation": "Silhouette score ranges from -1 to +1, measuring how well points fit their assigned cluster vs. neighbors.",
                "difficulty_weight": 1.4,
            },
            {
                "question_text": "What does Principal Component Analysis (PCA) maximize on its first component?",
                "option_a": "Class purity",
                "option_b": "Projected variance of the data",
                "option_c": "Number of clusters",
                "option_d": "L1 sparsity",
                "correct_option": "B",
                "explanation": "PCA finds orthogonal directions (principal components) capturing maximum variance.",
                "difficulty_weight": 1.5,
            },
            {
                "question_text": "High training accuracy paired with poor validation accuracy typically indicates:",
                "option_a": "Underfitting",
                "option_b": "Overfitting",
                "option_c": "Perfect generalization",
                "option_d": "Zero variance",
                "correct_option": "B",
                "explanation": "Overfitting occurs when a model memorizes noise in training data and fails to generalize.",
                "difficulty_weight": 1.1,
            },
        ],
    },
    {
        "subject_slug": "web-engineering",
        "topic_slug": "flask-rest-apis",
        "title": "Modern Web & Flask REST Architecture",
        "description": "Verify your skills in HTTP semantics, Flask Blueprints, async JS, and web security.",
        "difficulty": "intermediate",
        "time_limit_minutes": 12,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "Which HTTP status code is most appropriate when a POST request successfully creates a new resource?",
                "option_a": "200 OK",
                "option_b": "201 Created",
                "option_c": "204 No Content",
                "option_d": "400 Bad Request",
                "correct_option": "B",
                "explanation": "`201 Created` explicitly indicates a new resource was created by the request.",
                "difficulty_weight": 1.1,
            },
            {
                "question_text": "What is the primary purpose of Flask Blueprints?",
                "option_a": "To compile CSS into JavaScript",
                "option_b": "To organize routes and templates into modular components",
                "option_c": "To replace SQLite with MongoDB",
                "option_d": "To encrypt HTML files",
                "correct_option": "B",
                "explanation": "Blueprints let you decompose a Flask application into clean, reusable modules.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "Why should session cookies set `HttpOnly=True`?",
                "option_a": "To compress cookie headers",
                "option_b": "To prevent client-side JavaScript from reading the session cookie via XSS",
                "option_c": "To allow cross-site tracking",
                "option_d": "To make cookies persist forever",
                "correct_option": "B",
                "explanation": "`HttpOnly` blocks `document.cookie` access, reducing session theft risk if XSS occurs.",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "In modern JavaScript, what does `await fetch(url)` return first?",
                "option_a": "The parsed JSON array directly",
                "option_b": "A Response object whose `.json()` method is also asynchronous",
                "option_c": "An HTML string",
                "option_d": "A WebSocket stream",
                "correct_option": "B",
                "explanation": "`fetch()` resolves to a `Response`; you then call `await response.json()` to parse the JSON body.",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "Which CSS property controls glassmorphism background blurring behind a translucent card?",
                "option_a": "box-shadow",
                "option_b": "backdrop-filter: blur(...)",
                "option_c": "z-index",
                "option_d": "mix-blend-mode",
                "correct_option": "B",
                "explanation": "`backdrop-filter: blur(...)` applies a frosted-glass blur to whatever renders behind the element.",
                "difficulty_weight": 1.1,
            },
        ],
    },
    {
        "subject_slug": "mathematics-linear-algebra",
        "topic_slug": "vectors-dot-products",
        "title": "Linear Algebra & Probability for AI",
        "description": "Test core math concepts powering machine learning: vectors, matrices, Bayes' rule, and gradients.",
        "difficulty": "intermediate",
        "time_limit_minutes": 15,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "Two non-zero vectors whose dot product equals 0 are:",
                "option_a": "Parallel",
                "option_b": "Orthogonal (perpendicular)",
                "option_c": "Identical",
                "option_d": "Unit vectors",
                "correct_option": "B",
                "explanation": "Since a·b = ||a|| ||b|| cos(theta), a dot product of 0 means cos(theta)=0, i.e., 90 degrees apart.",
                "difficulty_weight": 1.1,
            },
            {
                "question_text": "If matrix A has shape (3, 4) and matrix B has shape (4, 2), what is the shape of A @ B?",
                "option_a": "(4, 4)",
                "option_b": "(3, 2)",
                "option_c": "(2, 3)",
                "option_d": "Multiplication is undefined",
                "correct_option": "B",
                "explanation": "Multiplying an (m x n) matrix by an (n x p) matrix produces an (m x p) matrix: (3, 2).",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "What does Bayes' Theorem compute?",
                "option_a": "The determinant of a covariance matrix",
                "option_b": "Posterior probability P(A|B) from likelihood, prior, and evidence",
                "option_c": "Eigenvalues of a symmetric matrix",
                "option_d": "Gradient step size",
                "correct_option": "B",
                "explanation": "Bayes' Theorem updates prior belief P(A) using new evidence B: P(A|B) = P(B|A)P(A)/P(B).",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "In gradient descent, moving in the direction of the NEGATIVE gradient seeks to:",
                "option_a": "Maximize the loss function",
                "option_b": "Minimize the loss function along the steepest descent direction",
                "option_c": "Increase learning rate exponentially",
                "option_d": "Shuffle training batches",
                "correct_option": "B",
                "explanation": "The gradient points toward steepest ascent, so stepping opposite to it reduces the loss.",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "What is the cosine similarity between two identical positive vectors?",
                "option_a": "0",
                "option_b": "-1",
                "option_c": "1",
                "option_d": "0.5",
                "correct_option": "C",
                "explanation": "Identical directions have angle 0 degrees, and cos(0) = 1.",
                "difficulty_weight": 1.1,
            },
        ],
    },
    {
        "subject_slug": "database-systems-sql",
        "topic_slug": "sql-joins-aggregations",
        "title": "Relational Databases & SQL Mastery",
        "description": "Assess your command of SQL joins, normalization, indexing, and ACID transactions.",
        "difficulty": "beginner",
        "time_limit_minutes": 10,
        "passing_score": 70.0,
        "questions": [
            {
                "question_text": "Which SQL clause filters grouped aggregate results AFTER `GROUP BY` has run?",
                "option_a": "WHERE",
                "option_b": "HAVING",
                "option_c": "ORDER BY",
                "option_d": "DISTINCT",
                "correct_option": "B",
                "explanation": "`WHERE` filters individual rows before grouping, whereas `HAVING` filters groups after `GROUP BY`.",
                "difficulty_weight": 1.2,
            },
            {
                "question_text": "Which join returns all rows from the left table and matching rows (or NULLs) from the right table?",
                "option_a": "INNER JOIN",
                "option_b": "LEFT JOIN",
                "option_c": "CROSS JOIN",
                "option_d": "SELF JOIN",
                "correct_option": "B",
                "explanation": "`LEFT JOIN` preserves every left-table record even when no match exists in the right table.",
                "difficulty_weight": 1.0,
            },
            {
                "question_text": "What does the 'A' in ACID database transactions stand for?",
                "option_a": "Availability",
                "option_b": "Atomicity",
                "option_c": "Asynchronous",
                "option_d": "Aggregation",
                "correct_option": "B",
                "explanation": "Atomicity guarantees an all-or-nothing transaction: either every change commits or none do.",
                "difficulty_weight": 1.1,
            },
            {
                "question_text": "When is adding a database index most beneficial?",
                "option_a": "On columns frequently used in WHERE, JOIN, and ORDER BY clauses on large tables",
                "option_b": "On every single column of a 5-row table",
                "option_c": "Only when tables are write-heavy and never queried",
                "option_d": "Instead of primary keys",
                "correct_option": "A",
                "explanation": "Indexes speed up read lookups and joins dramatically, at a small write/storage overhead.",
                "difficulty_weight": 1.3,
            },
            {
                "question_text": "In SQLite, which PRAGMA enables enforcement of FOREIGN KEY constraints per connection?",
                "option_a": "PRAGMA cache_size=100;",
                "option_b": "PRAGMA foreign_keys=ON;",
                "option_c": "PRAGMA journal_mode=DELETE;",
                "option_d": "PRAGMA strict_types=1;",
                "correct_option": "B",
                "explanation": "SQLite requires `PRAGMA foreign_keys=ON;` on each connection to enforce foreign key cascades.",
                "difficulty_weight": 1.4,
            },
        ],
    },
]


def sync_curriculum_topics(commit: bool = True) -> dict:
    """Non-destructively insert missing shared subjects and topics from CURRICULUM_DATA."""
    summary = {"subjects_created": 0, "topics_created": 0}

    subject_map: dict[str, Subject] = {
        s.slug: s for s in Subject.query.filter(Subject.owner_id.is_(None)).all()
    }
    topic_map: dict[tuple[str, str], Topic] = {}
    for subj in subject_map.values():
        for topic in subj.topics:
            if topic.owner_id is None:
                topic_map[(subj.slug, topic.slug)] = topic

    for subj_data in CURRICULUM_DATA:
        subject = subject_map.get(subj_data["slug"])
        if subject is None:
            subject = Subject(
                name=subj_data["name"],
                slug=subj_data["slug"],
                description=subj_data["description"],
                category=subj_data["category"],
                difficulty_level=subj_data["difficulty_level"],
                icon=subj_data["icon"],
                accent_color=subj_data["accent_color"],
            )
            db.session.add(subject)
            db.session.flush()
            subject_map[subject.slug] = subject
            summary["subjects_created"] += 1

        for topic_data in subj_data["topics"]:
            key = (subject.slug, topic_data["slug"])
            if key not in topic_map:
                topic = Topic(
                    subject_id=subject.id,
                    title=topic_data["title"],
                    slug=topic_data["slug"],
                    description=topic_data["description"],
                    difficulty=topic_data["difficulty"],
                    order_index=topic_data["order_index"],
                    estimated_minutes=topic_data["estimated_minutes"],
                    resource_summary=topic_data["resource_summary"],
                    key_concepts_json=json.dumps(topic_data["key_concepts"]),
                )
                db.session.add(topic)
                db.session.flush()
                topic_map[key] = topic
                summary["topics_created"] += 1

    if commit and (summary["subjects_created"] or summary["topics_created"]):
        db.session.commit()
    return summary


def seed_database(include_demo_user: bool = True) -> dict:
    """Populate initial curriculum, quizzes, and optional demo student data idempotently."""
    sync_summary = sync_curriculum_topics(commit=False)
    summary = {
        "subjects_created": sync_summary["subjects_created"],
        "topics_created": sync_summary["topics_created"],
        "quizzes_created": 0,
        "questions_created": 0,
        "demo_user_created": False,
    }

    subject_map: dict[str, Subject] = {
        s.slug: s for s in Subject.query.filter(Subject.owner_id.is_(None)).all()
    }
    topic_map: dict[tuple[str, str], Topic] = {}
    for subj in subject_map.values():
        for topic in subj.topics:
            topic_map[(subj.slug, topic.slug)] = topic

    # 2. Seed Quizzes and Questions
    existing_quiz_titles = {q.title for q in Quiz.query.all()}
    quiz_by_title: dict[str, Quiz] = {q.title: q for q in Quiz.query.all()}

    for quiz_data in QUIZ_DATA:
        if quiz_data["title"] in existing_quiz_titles:
            continue

        subject = subject_map[quiz_data["subject_slug"]]
        topic = topic_map.get((quiz_data["subject_slug"], quiz_data["topic_slug"]))
        quiz = Quiz(
            subject_id=subject.id,
            topic_id=topic.id if topic else None,
            title=quiz_data["title"],
            description=quiz_data["description"],
            difficulty=quiz_data["difficulty"],
            time_limit_minutes=quiz_data["time_limit_minutes"],
            passing_score=quiz_data["passing_score"],
            is_active=True,
        )
        db.session.add(quiz)
        db.session.flush()
        quiz_by_title[quiz.title] = quiz
        summary["quizzes_created"] += 1

        for idx, q_data in enumerate(quiz_data["questions"], start=1):
            question = Question(
                quiz_id=quiz.id,
                topic_id=topic.id if topic else None,
                question_text=q_data["question_text"],
                option_a=q_data["option_a"],
                option_b=q_data["option_b"],
                option_c=q_data["option_c"],
                option_d=q_data["option_d"],
                correct_option=q_data["correct_option"],
                explanation=q_data["explanation"],
                difficulty_weight=q_data["difficulty_weight"],
                order_index=idx,
            )
            db.session.add(question)
            summary["questions_created"] += 1

    # 3. Seed realistic demo student with attempts, planner & AI insights
    if include_demo_user and User.query.filter_by(username="alex_morgan").first() is None:
        demo_user = User(
            full_name="Alex Morgan",
            username="alex_morgan",
            email="alex@lumina.ai",
            role="student",
            learning_goal="Build strong foundations in Machine Learning, Python, and Linear Algebra",
            daily_study_hours=2.5,
            preferred_difficulty="intermediate",
            avatar_color="#6366f1",
            streak_days=6,
            total_xp=1240,
        )
        demo_user.set_password("Student@123")
        db.session.add(demo_user)
        db.session.flush()
        summary["demo_user_created"] = True

        now = datetime.now(timezone.utc)
        today = date.today()

        # Historical quiz attempts across subjects to drive analytics & AI recommendations
        attempt_specs = [
            ("Python Data Structures Mastery Check", 100.0, 5, 5, 290, True, 150, 9),
            ("Modern Web & Flask REST Architecture", 80.0, 4, 5, 360, True, 120, 7),
            ("Relational Databases & SQL Mastery", 80.0, 4, 5, 340, True, 120, 5),
            ("Algorithms, Recursion & Graph Traversals", 80.0, 4, 5, 420, True, 130, 4),
            ("ML Preprocessing & Scikit-Learn Pipelines", 60.0, 3, 5, 410, False, 70, 2),
            ("Linear Algebra & Probability for AI", 40.0, 2, 5, 510, False, 50, 1),
        ]

        for quiz_title, score, correct, total, secs, passed, xp, days_ago in attempt_specs:
            quiz = quiz_by_title.get(quiz_title)
            if not quiz:
                continue
            answers_breakdown = {}
            for idx, question in enumerate(quiz.questions):
                is_right = idx < correct
                chosen = question.correct_option if is_right else (
                    "A" if question.correct_option != "A" else "B"
                )
                answers_breakdown[str(question.id)] = {
                    "selected": chosen,
                    "correct": question.correct_option,
                    "is_correct": is_right,
                }
            db.session.add(
                QuizAttempt(
                    user_id=demo_user.id,
                    quiz_id=quiz.id,
                    score_percentage=score,
                    correct_count=correct,
                    total_questions=total,
                    time_taken_seconds=secs,
                    passed=passed,
                    xp_earned=xp,
                    answers_json=json.dumps(answers_breakdown),
                    completed_at=now - timedelta(days=days_ago),
                )
            )

        # Topic mastery progress records
        progress_specs = [
            ("python-algorithms", "python-data-structures", "completed", 95.0, 45),
            ("python-algorithms", "recursion-divide-conquer", "completed", 84.0, 60),
            ("python-algorithms", "trees-graphs-traversals", "in_progress", 76.0, 50),
            ("web-engineering", "html5-css3-layout", "completed", 90.0, 40),
            ("web-engineering", "flask-rest-apis", "completed", 82.0, 55),
            ("database-systems-sql", "sql-joins-aggregations", "completed", 80.0, 50),
            ("data-science-ml", "eda-preprocessing", "in_progress", 60.0, 45),
            ("mathematics-linear-algebra", "vectors-dot-products", "in_progress", 42.0, 35),
        ]
        for subj_slug, top_slug, status, mastery, mins in progress_specs:
            topic = topic_map.get((subj_slug, top_slug))
            if not topic:
                continue
            db.session.add(
                TopicProgress(
                    user_id=demo_user.id,
                    topic_id=topic.id,
                    status=status,
                    mastery_score=mastery,
                    time_spent_minutes=mins,
                    last_studied_at=now - timedelta(days=1),
                    completed_at=(now - timedelta(days=2)) if status == "completed" else None,
                )
            )

        # Study sessions for today and upcoming days
        math_subj = subject_map["mathematics-linear-algebra"]
        ml_subj = subject_map["data-science-ml"]
        py_subj = subject_map["python-algorithms"]
        db.session.add_all(
            [
                StudySession(
                    user_id=demo_user.id,
                    subject_id=math_subj.id,
                    topic_id=topic_map[("mathematics-linear-algebra", "vectors-dot-products")].id,
                    title="Deep Review: Vectors, Dot Products & Norms",
                    notes="Focus on cosine similarity & projection formulas before retaking the Linear Algebra quiz.",
                    scheduled_date=today,
                    start_time="17:00",
                    end_time="18:00",
                    duration_minutes=60,
                    priority="high",
                    status="planned",
                    is_ai_suggested=True,
                ),
                StudySession(
                    user_id=demo_user.id,
                    subject_id=ml_subj.id,
                    topic_id=topic_map[("data-science-ml", "eda-preprocessing")].id,
                    title="Practice Scikit-learn Pipelines & Encoding",
                    notes="Review why fitting scalers on test data causes data leakage.",
                    scheduled_date=today + timedelta(days=1),
                    start_time="18:30",
                    end_time="19:30",
                    duration_minutes=60,
                    priority="high",
                    status="planned",
                    is_ai_suggested=True,
                ),
                StudySession(
                    user_id=demo_user.id,
                    subject_id=py_subj.id,
                    topic_id=topic_map[("python-algorithms", "dynamic-programming")].id,
                    title="Explore Dynamic Programming Foundations",
                    notes="Advance to the next milestone in your Python track.",
                    scheduled_date=today + timedelta(days=2),
                    start_time="19:00",
                    end_time="20:00",
                    duration_minutes=60,
                    priority="medium",
                    status="planned",
                    is_ai_suggested=False,
                ),
            ]
        )

        # Initial personalized learning path
        path = LearningPath(
            user_id=demo_user.id,
            subject_id=None,
            title="AI-Adaptive Mastery Roadmap",
            description="Prioritized sequence balancing weak-subject recovery with high-momentum tracks.",
            is_ai_generated=True,
        )
        db.session.add(path)
        db.session.flush()

        path_steps = [
            (
                topic_map[("mathematics-linear-algebra", "vectors-dot-products")],
                1,
                "high",
                "in_progress",
                "Recent quiz score (40%) shows high-impact room for improvement in Linear Algebra basics.",
            ),
            (
                topic_map[("data-science-ml", "eda-preprocessing")],
                2,
                "high",
                "recommended",
                "Strengthen preprocessing & pipeline hygiene (60%) before moving to supervised models.",
            ),
            (
                topic_map[("mathematics-linear-algebra", "matrices-eigenvalues")],
                3,
                "medium",
                "recommended",
                "Essential bridge between vector geometry and PCA dimensionality reduction.",
            ),
            (
                topic_map[("python-algorithms", "dynamic-programming")],
                4,
                "medium",
                "recommended",
                "You scored 80-100% in Python fundamentals—ready for advanced algorithmic optimization.",
            ),
        ]
        for topic, order_idx, priority, status, reason in path_steps:
            db.session.add(
                LearningPathStep(
                    learning_path_id=path.id,
                    topic_id=topic.id,
                    step_order=order_idx,
                    priority_label=priority,
                    status=status,
                    ai_reason=reason,
                )
            )

        # Initial persisted AI recommendations
        db.session.add_all(
            [
                Recommendation(
                    user_id=demo_user.id,
                    subject_id=math_subj.id,
                    topic_id=topic_map[("mathematics-linear-algebra", "vectors-dot-products")].id,
                    recommendation_type="weak_topic",
                    title="Boost Mathematics & Linear Algebra Fundamentals",
                    message="Your last quiz averaged 40%. Schedule a focused 60-minute review on Vectors, Dot Products & Bayes' Theorem.",
                    confidence_score=0.94,
                    priority_score=0.95,
                ),
                Recommendation(
                    user_id=demo_user.id,
                    subject_id=ml_subj.id,
                    topic_id=topic_map[("data-science-ml", "eda-preprocessing")].id,
                    recommendation_type="revision",
                    title="Revisit ML Preprocessing & Leakage Prevention",
                    message="You scored 60% on ML Preprocessing. Practice Pipeline + StandardScaler workflows to pass the 70% mastery threshold.",
                    confidence_score=0.89,
                    priority_score=0.84,
                ),
                Recommendation(
                    user_id=demo_user.id,
                    subject_id=py_subj.id,
                    topic_id=topic_map[("python-algorithms", "dynamic-programming")].id,
                    recommendation_type="challenge",
                    title="Unlock Advanced Python Challenge",
                    message="With 90% average mastery in Python & Algorithms, you are ready to tackle Dynamic Programming Foundations.",
                    confidence_score=0.91,
                    priority_score=0.72,
                ),
            ]
        )

    db.session.commit()
    return summary
