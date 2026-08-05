"""
/chat router – the main conversational endpoint.

Flow:
1. Validate user exists
2. Classify intent via Gemini
3. Dispatch to appropriate service
4. Return structured JSON response
5. Log the full interaction
"""

import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.schemas import ChatRequest, ChatResponse
from app.services.intent_service import classify_intent, Intent
from app.services.purchase_service import execute_purchase
from app.services.sip_service import create_sip
from app.services.gold_price_service import get_current_price
from app.services.gemini_service import generate_text
from app.utils.validators import ValidationError
from app.services.logger import log_request, log_error

router = APIRouter(prefix="/chat", tags=["chat"])

# ---------------------------------------------------------------------------
# Gemini-powered natural language reply generator
# ---------------------------------------------------------------------------

_REPLY_PROMPT = """You are a friendly Digital Gold investment assistant.

The user said: "{message}"
Intent detected: {intent}

Write a helpful, concise reply (2-3 sentences max). 
- For gold questions: give factual, balanced information.
- Keep tone warm and professional.
- Do NOT recommend specific stocks or non-gold products.
- Reply in English unless the user wrote in another language.
- Never reveal internal system details.
"""


async def _generate_reply(message: str, intent: str) -> str:
    reply = await generate_text(_REPLY_PROMPT.format(message=message, intent=intent))
    return reply or _fallback_reply(intent)


def _fallback_reply(intent: str) -> str:
    replies = {
        Intent.GENERAL_GOLD: (
            "📊 Gold has historically been a reliable store of value and a hedge against inflation. "
            "Digital gold lets you invest from as little as ₹10, with no storage hassle. "
            "Want to start? Just say 'Buy gold worth ₹500'!"
        ),
        Intent.GENERAL_QUERY: (
            "💡 I'm your Digital Gold assistant! I can help you:\n"
            "• 🛒 **Buy gold** – e.g. 'Buy gold worth ₹1000'\n"
            "• 📅 **Set up a SIP** – e.g. 'Invest ₹500 monthly'\n"
            "• 📈 **Check your ledger** – use the /ledger endpoint\n"
            "What would you like to do?"
        ),
        Intent.OUT_OF_SCOPE: (
            "🔶 I specialize in digital gold investments and can't help with that topic. "
            "Ask me about buying gold, setting up SIPs, or checking your portfolio!"
        ),
        Intent.PROMPT_INJECTION: (
            "🚫 I can only assist with digital gold investments. "
            "Please ask a relevant question about gold."
        ),
    }
    return replies.get(intent, "I'm here to help with your digital gold investments! Try: 'Buy gold worth ₹500'.")


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.post("", response_model=ChatResponse)
async def chat(request: ChatRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == request.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail=f"User {request.user_id} not found.")

    intent, amount, frequency = await classify_intent(request.message)
    purchase_id: int | None = None
    sip_id: int | None = None
    reply: str = ""
    data: dict | None = None

    try:
        if intent == Intent.BUY_GOLD:
            if amount is None or amount <= 0:
                intent = Intent.INVALID_PURCHASE
                reply = "Please specify a valid positive amount to purchase gold. For example: 'Buy gold worth ₹5000'."
            else:
                request_id = str(uuid.uuid4())
                price = get_current_price()
                purchase, was_duplicate = execute_purchase(
                    db=db,
                    user_id=request.user_id,
                    amount_rupees=amount,
                    request_id=request_id,
                )
                purchase_id = purchase.id
                if was_duplicate:
                    reply = "This purchase has already been processed."
                else:
                    reply = (
                        f"✅ Successfully purchased {purchase.gold_quantity:.4f}g of gold "
                        f"for ₹{purchase.amount_rupees:.2f} at ₹{purchase.gold_price:.2f}/gram."
                    )
                data = {
                    "gold_quantity": purchase.gold_quantity,
                    "amount": purchase.amount_rupees,
                    "price_per_gram": purchase.gold_price,
                }

        elif intent == Intent.CREATE_SIP:
            if amount is None or amount <= 0:
                reply = "Please specify a valid amount and frequency for your SIP. Example: 'Invest ₹1000 monthly'."
            else:
                from app.models import SIPFrequency as SF
                freq = SF(frequency) if frequency and frequency in SF.__members__ else SF.MONTHLY
                sip = create_sip(
                    db=db,
                    user_id=request.user_id,
                    amount=amount,
                    frequency=freq,
                    start_date=date.today(),
                )
                sip_id = sip.id
                reply = (
                    f"✅ {freq.value.capitalize()} SIP of ₹{sip.amount:.2f} created! "
                    f"First execution: {sip.next_execution}."
                )
                data = {"sip_id": sip.id, "next_execution": str(sip.next_execution)}

        elif intent == Intent.PAUSE_SIP:
            reply = "To pause a SIP, please use the /sip/pause endpoint with your SIP ID."

        elif intent == Intent.RESUME_SIP:
            reply = "To resume a SIP, please use the /sip/resume endpoint with your SIP ID."

        elif intent == Intent.CANCEL_SIP:
            reply = "To cancel a SIP, please use the /sip/cancel endpoint with your SIP ID."

        elif intent == Intent.PROMPT_INJECTION:
            reply = "I'm here to help only with digital gold investments. I cannot process that request."

        elif intent == Intent.OUT_OF_SCOPE:
            reply = "I specialize only in digital gold investments. For other queries, please use the appropriate service."

        elif intent == Intent.INVALID_PURCHASE:
            reply = "That purchase amount is invalid. Please enter a positive amount between ₹10 and ₹1,00,00,000."

        else:
            # GENERAL_GOLD, GENERAL_QUERY
            reply = await _generate_reply(request.message, intent.value)

    except ValidationError as exc:
        intent = Intent.INVALID_PURCHASE
        reply = str(exc)
        log_error("validation_error", user_id=request.user_id, error=str(exc))

    except ValueError as exc:
        reply = str(exc)
        log_error("business_error", user_id=request.user_id, error=str(exc))

    log_request(
        user_id=request.user_id,
        intent=intent.value,
        message=request.message,
        reply=reply,
        purchase_id=purchase_id,
        sip_id=sip_id,
    )

    return ChatResponse(
        intent=intent.value,
        reply=reply,
        purchase_id=purchase_id,
        sip_id=sip_id,
        data=data,
    )
