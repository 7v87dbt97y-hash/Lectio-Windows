"""Delivery follows a workbook's task identity, even when its export reports a gap."""
from lectio_core.tasks.processed_tasks import task_key


def excel_delivery_keys(context):
    keys=set(context.get('_excel_answer_keys',()))
    for source in context.get('sources',[]):
        if source.get('source_kind')!='excel':continue
        # A failed, explicitly linked workbook remains an Excel task, never a Word fallback.
        if not source.get('error') or source.get('task_title'):keys.add(task_key(source))
    return keys
