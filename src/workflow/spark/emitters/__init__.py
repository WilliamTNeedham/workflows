# docs/spark/emitters.md
from workflow.spark.emitters.clean import CLEAN_EMITTERS
from workflow.spark.emitters.columns import COLUMN_EMITTERS
from workflow.spark.emitters.combine import COMBINE_EMITTERS
from workflow.spark.emitters.group import GROUP_EMITTERS
from workflow.spark.emitters.io import IO_EMITTERS
from workflow.spark.emitters.json import JSON_EMITTERS
from workflow.spark.emitters.rows import ROW_EMITTERS
from workflow.spark.notebook import Emit

EMITTERS: dict[str, Emit] = {
    **IO_EMITTERS,
    **ROW_EMITTERS,
    **COLUMN_EMITTERS,
    **CLEAN_EMITTERS,
    **COMBINE_EMITTERS,
    **GROUP_EMITTERS,
    **JSON_EMITTERS,
}
