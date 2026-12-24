"""Bounded retries for read-only requests; form submissions are never repeated."""
import asyncio
from lectio_core.foundation.public_errors import transient_request_error


async def read_response(request,url,*,headers=None,timeouts=(25000,35000),guarded=False):
    # A large teacher file (a 38 MB PowerPoint) needs longer than a page: callers pass longer timeouts.
    # guarded: an address a teacher or document chose; it and every redirect are checked (reading_policy).
    for attempt,timeout in enumerate(timeouts):
        last=attempt==len(timeouts)-1
        try:
            options={'timeout':timeout}
            if headers is not None:options['headers']=headers
            if guarded:
                from lectio_core.lectio.reading_policy import guarded_get
                response=await guarded_get(request,url,**options)
            else:response=await request.get(url,**options)
        except Exception as error:
            if last or not transient_request_error(error):raise
        else:
            if last or getattr(response,'status',None) not in (502,503,504):return response
            dispose=getattr(response,'dispose',None)
            if dispose is not None:await dispose()
        await asyncio.sleep(.4)


def file_status_error(status):
    """Why a file could not be fetched, in Danish with its status number. Never the words "log ind"/"login":
    those make the app offer a material login and skip the saved copy, a choice the status alone cannot make."""
    if status in (401,403):return f'Filen kunne ikke hentes: der er ikke adgang til den (HTTP {status}).'
    if status in (404,410):return f'Filen findes ikke længere på adressen (HTTP {status}).'
    if status>=500:return f'Serveren med filen svarer ikke normalt lige nu (HTTP {status}). Prøv igen senere.'
    return f'Filen kunne ikke hentes (HTTP {status}).'
