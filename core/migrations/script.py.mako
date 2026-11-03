"""${message}"""

from alembic import op
import sqlalchemy as sa
${imports if imports else ""}

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


# вход: нет
# выход: нет
# назначение: применить изменения схемы
def upgrade() -> None:
    ${upgrades if upgrades else "pass"}


# вход: нет
# выход: нет
# назначение: отменить изменения схемы
def downgrade() -> None:
    ${downgrades if downgrades else "pass"}
