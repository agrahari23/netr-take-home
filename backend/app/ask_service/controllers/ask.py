"""POST /api/ask and /api/ask/reset."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from app.ask_service import dtos as D
from app.ask_service.controllers.deps import get_limiter, get_service
from app.ask_service.services import AskError, AskService, QuestionLimiter, TooManyQuestions

log = logging.getLogger("ask")

router = APIRouter(prefix="/api/ask", tags=["ask"])


def _http(e: AskError) -> HTTPException:
    return HTTPException(status_code=e.status_code, detail=e.message,
                         headers={"Retry-After": str(e.retry_after)} if e.retry_after else None)


# Plain `def`, not async: FastAPI runs it in a worker thread, so a slow model call doesn't block the dashboard.
@router.post("", response_model=D.AskOut, summary="Ask a question in plain English")
def ask(req: D.AskIn, request: Request, service: AskService = Depends(get_service),
        limiter: QuestionLimiter = Depends(get_limiter)):
    try:
        wait = limiter.hit(request.client.host if request.client else "unknown")
        if wait:
            raise TooManyQuestions(retry_after=wait)
        return service.ask(req)
    except AskError as e:
        raise _http(e)
    except Exception:
        # Handled here because FastAPI's own 500 has no CORS headers, so the browser would report it as
        # "can't reach the server". The details go to the log, never to the user.
        log.exception("unexpected error while answering")
        raise HTTPException(status_code=500, detail="Something went wrong while answering. Please try again.")


@router.post("/reset", status_code=204, summary="Forget this chat")
def reset(req: D.ResetIn, service: AskService = Depends(get_service)):
    service.reset(req.session_id)
