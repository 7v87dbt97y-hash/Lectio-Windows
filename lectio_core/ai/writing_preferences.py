"""Track the subject preferences actually used for each generated task attempt."""
from __future__ import annotations

import hashlib
import json


def writing_preferences_signature(profile):
    # Calculation references are matched per task by calculation_versions.
    # Keeping them out here prevents an ABC example from rewriting Wilson tasks.
    # Module writing choices are tracked separately by style_signature.
    fields=('subject','instruction','task_layout','calculation_layout','examples',
            'feedback_notes','instruction_references','layout_references','_example_images')
    text_fields={'subject','instruction','task_layout','calculation_layout'}
    value={field:profile.get(field,'') if field in text_fields else profile.get(field,[])
           for field in fields}
    data=json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    return 'writing-preferences-v1:'+hashlib.sha256(data.encode('utf-8')).hexdigest()
