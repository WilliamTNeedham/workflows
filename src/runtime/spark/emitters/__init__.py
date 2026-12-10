# docs/spark/emitters.md
from runtime.spark.emitters.clean import CLEAN_EMITTERS
from runtime.spark.emitters.columns import COLUMN_EMITTERS
from runtime.spark.emitters.combine import COMBINE_EMITTERS
from runtime.spark.emitters.group import GROUP_EMITTERS
from runtime.spark.emitters.io import IO_EMITTERS
from runtime.spark.emitters.json import JSON_EMITTERS
from runtime.spark.emitters.rows import ROW_EMITTERS
from runtime.spark.notebook import Emit

EMITTERS: dict[str, Emit] = {
    **IO_EMITTERS,
    **ROW_EMITTERS,
    **COLUMN_EMITTERS,
    **CLEAN_EMITTERS,
    **COMBINE_EMITTERS,
    **GROUP_EMITTERS,
    **JSON_EMITTERS,
}
