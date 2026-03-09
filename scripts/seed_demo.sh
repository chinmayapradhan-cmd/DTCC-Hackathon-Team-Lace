#!/bin/bash
echo "=== Seeding LACE Demo Data ==="
cd /home/runner/workspace/backend
python -m alembic upgrade head
python -c "from app.seed import seed_database; seed_database()"
echo "=== Done ==="
