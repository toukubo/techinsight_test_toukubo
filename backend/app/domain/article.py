from typing import Literal

# The 4 categories of the provided CSV. The database stores a plain string;
# the API and the CSV import check the value against this type.
Category = Literal["AI/ML", "Backend", "Frontend", "DevOps"]
