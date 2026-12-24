"""Bound visual input without treating optional teaching images as missing work."""
from collections import deque


def select_context_images(images, limit=24):
    unique=[];seen=set()
    for image in images:
        if image['image_path'] in seen:continue
        seen.add(image['image_path']);unique.append(image)
    required=[image for image in unique if image.get('required')]
    selected=required[:limit];errors=[]
    for image in required[limit:]:
        errors.append(dict(title=image['title'],text='',file=image.get('file',''),
                           error='En nødvendig opgavefigur kunne ikke medtages inden for billedgrænsen. Opgaven skal opdeles i mindre dele.'))
    # Round robin across sources: a long video or presentation must not consume
    # all remaining slots before the other source has even one representative.
    groups={}
    for image in unique:
        if image.get('required'):continue
        key=image.get('visual_source') or image.get('file') or image['title'].split(' · ')[0]
        groups.setdefault(key,[]).append(image)
    queues=[deque(sorted(group,key=lambda v:not v.get('priority'))) for group in groups.values()]
    while queues and len(selected)<limit:
        for queue in list(queues):
            if len(selected)==limit:break
            selected.append(queue.popleft())
            if not queue:queues.remove(queue)
    return selected,errors


NEEDED_PER_TASK = 6
# The tasks' own pictures together: the rest of the picture room (select_context_images) stays for slides,
# video frames and the reading's figures, also in a lesson with many illustrated exercises.
NEEDED_IN_ALL = 16


def carry_task_pictures(tasks, links):
    """The picture in an exercise is part of the exercise ("Kan du se, hvem det er?" over a photo of an advert).

    A task read from a book link takes that link's place among the materials. The link's pictures go with the task,
    marked as needed, so they are not left out with the link or crowded out by slides and video frames.
    The tasks share what can be needed: with many illustrated exercises each gets fewer needed pictures, and the
    others take their turn with the other materials instead of filling the whole room or being reported as missing.
    tasks: the selected sources that are tasks (changed in place); links: the lesson's links. Returns how many tasks got pictures.
    """
    pictures = {link.get('url'): link['images'] for link in links if link.get('url') and link.get('images')}
    given = 0
    inline = []
    for task in tasks:
        if not task.get('images'):
            found = next((pictures[url] for url in [task.get('url', '')] + list(task.get('resolved_urls') or []) if url in pictures), None)
            if not found:
                continue
            task['images'] = [dict(picture) for picture in found]
            given += 1
        # An exercise read from a book page: its own pictures are needed and carry the exercise's name. The same
        # picture also stands on the chapter's page; without this it reached the AI as a picture of the reading.
        # A worksheet file has a picture of every page; those keep sharing the room with the other materials.
        if not (task.get('source_file') or task.get('file')):
            inline.append(task)
    share = max(1, min(NEEDED_PER_TASK, NEEDED_IN_ALL // max(1, len(inline))))
    left = NEEDED_IN_ALL
    for task in inline:
        needed = min(share, left, len(task['images']))
        left -= needed
        task['images'] = ([dict(picture, priority=True, required=True) for picture in task['images'][:needed]]
                          + [dict(picture, priority=True) for picture in task['images'][needed:NEEDED_PER_TASK]]
                          + list(task['images'][NEEDED_PER_TASK:]))
    return given
