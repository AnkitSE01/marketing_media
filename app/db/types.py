"""Cross-dialect large text: LONGTEXT on MySQL, unlimited TEXT on SQLite."""

from sqlalchemy import Text
from sqlalchemy.dialects.mysql import LONGTEXT

LongText = Text().with_variant(LONGTEXT(), "mysql")
