"""
Fari AI Platform - Single File Django Application
Run with: python fari_ai.py
Requirements: pip install django djangorestframework
"""

import os
import sys
import json
import datetime

# ─── Django Setup ────────────────────────────────────────────────────────────

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "__main__")

from django.conf import settings

if not settings.configured:
    settings.configure(
        DEBUG=True,
        SECRET_KEY="fari-ai-secret-key-gainsboro-infotech-2024",
        ALLOWED_HOSTS=["*"],
        INSTALLED_APPS=[
            "django.contrib.contenttypes",
            "django.contrib.auth",
            "rest_framework",
        ],
        DATABASES={
            "default": {
                "ENGINE": "django.db.backends.sqlite3",
                "NAME": "fari_ai.db",
            }
        },
        ROOT_URLCONF=__name__,
        DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
    )

import django
django.setup()

# ─── Models ──────────────────────────────────────────────────────────────────

from django.db import models

class Call(models.Model):
    caller_name       = models.CharField(max_length=100)
    callback_number   = models.CharField(max_length=20)
    reason            = models.TextField()
    message           = models.TextField()
    routed_to         = models.CharField(max_length=100, blank=True)
    routing_method    = models.CharField(
        max_length=20,
        choices=[("slack", "Slack DM"), ("phone", "Phone Transfer")],
        default="slack",
    )
    timestamp         = models.DateTimeField(auto_now_add=True)
    status            = models.CharField(
        max_length=20,
        choices=[("received", "Received"), ("routed", "Routed"), ("resolved", "Resolved")],
        default="received",
    )

    class Meta:
        app_label = "fari_ai"

    def __str__(self):
        return f"Call from {self.caller_name} at {self.timestamp}"


class Appointment(models.Model):
    caller_name     = models.CharField(max_length=100)
    caller_number   = models.CharField(max_length=20)
    meeting_title   = models.CharField(max_length=200)
    scheduled_at    = models.DateTimeField()
    google_event_id = models.CharField(max_length=200, blank=True)
    confirmed       = models.BooleanField(default=False)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "fari_ai"

    def __str__(self):
        return f"{self.meeting_title} with {self.caller_name}"


class AgentConfig(models.Model):
    name              = models.CharField(max_length=100, default="Fari")
    voice             = models.CharField(max_length=50, default="warm-female")
    personality       = models.TextField(default="Professional, warm, and helpful.")
    knowledge_base    = models.TextField(blank=True)
    pronunciation_guide = models.TextField(blank=True)
    call_recording    = models.BooleanField(default=True)
    updated_at        = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "fari_ai"

    def __str__(self):
        return f"Agent Config: {self.name}"


class ConversationTuning(models.Model):
    trigger_phrase    = models.CharField(max_length=200)
    response_template = models.TextField()
    active            = models.BooleanField(default=True)
    created_at        = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "fari_ai"

    def __str__(self):
        return f"Tuning: {self.trigger_phrase}"


# ─── Run Migrations Inline ───────────────────────────────────────────────────

from django.db import connection

def create_tables():
    """Create all tables if they do not exist."""
    with connection.schema_editor() as schema_editor:
        for model in [Call, Appointment, AgentConfig, ConversationTuning]:
            try:
                schema_editor.create_model(model)
                print(f"  Created table: {model._meta.db_table}")
            except Exception:
                pass  # Table already exists


# ─── Services ────────────────────────────────────────────────────────────────

class CallAnsweringService:
    """
    Service 1: 24/7 Call Answering
    Handles every inbound call instantly with a warm, natural response.
    """

    GREETING = (
        "Thank you for calling. You have reached Fari, your AI assistant. "
        "We are available 24 hours a day, 7 days a week. How can I help you today?"
    )

    def answer_call(self, caller_name: str, callback_number: str, reason: str, message: str) -> dict:
        call = Call.objects.create(
            caller_name=caller_name,
            callback_number=callback_number,
            reason=reason,
            message=message,
            status="received",
        )
        return {
            "status": "answered",
            "call_id": call.id,
            "greeting": self.GREETING,
            "caller": caller_name,
            "timestamp": call.timestamp.isoformat(),
            "message": "Call answered instantly. No hold music, no missed opportunity.",
        }

    def list_calls(self) -> list:
        calls = Call.objects.all().order_by("-timestamp")
        return [
            {
                "id": c.id,
                "caller_name": c.caller_name,
                "callback_number": c.callback_number,
                "reason": c.reason,
                "message": c.message,
                "status": c.status,
                "timestamp": c.timestamp.isoformat(),
            }
            for c in calls
        ]


class SmartCallRoutingService:
    """
    Service 2: Smart Call Routing
    Routes calls to the right team member via Slack DM or live phone transfer.
    """

    ROUTING_RULES = {
        "billing":   {"team_member": "finance_team",   "method": "slack"},
        "support":   {"team_member": "support_team",   "method": "slack"},
        "sales":     {"team_member": "sales_team",     "method": "phone"},
        "emergency": {"team_member": "on_call_manager","method": "phone"},
        "general":   {"team_member": "reception",      "method": "slack"},
    }

    def route_call(self, call_id: int, reason: str) -> dict:
        try:
            call = Call.objects.get(id=call_id)
        except Call.DoesNotExist:
            return {"error": f"Call {call_id} not found."}

        category = self._classify_reason(reason)
        rule = self.ROUTING_RULES.get(category, self.ROUTING_RULES["general"])

        call.routed_to = rule["team_member"]
        call.routing_method = rule["method"]
        call.status = "routed"
        call.save()

        notification = self._send_notification(call, rule)

        return {
            "status": "routed",
            "call_id": call_id,
            "routed_to": rule["team_member"],
            "method": rule["method"],
            "category": category,
            "notification": notification,
            "message": f"Call routed to {rule['team_member']} via {rule['method'].upper()}.",
        }

    def _classify_reason(self, reason: str) -> str:
        reason_lower = reason.lower()
        if any(w in reason_lower for w in ["bill", "invoice", "payment"]):
            return "billing"
        if any(w in reason_lower for w in ["support", "help", "issue", "problem"]):
            return "support"
        if any(w in reason_lower for w in ["buy", "purchase", "sales", "price"]):
            return "sales"
        if any(w in reason_lower for w in ["urgent", "emergency", "critical"]):
            return "emergency"
        return "general"

    def _send_notification(self, call: Call, rule: dict) -> str:
        if rule["method"] == "slack":
            return (
                f"[Slack DM Sent] To: @{rule['team_member']} | "
                f"Caller: {call.caller_name} | Reason: {call.reason}"
            )
        return (
            f"[Phone Transfer Initiated] To: {rule['team_member']} | "
            f"Caller: {call.caller_name} | Number: {call.callback_number}"
        )


class MessageCaptureService:
    """
    Service 3: Automatic Message Capture
    Captures and structures caller details into a clean summary.
    """

    def capture_message(self, call_id: int) -> dict:
        try:
            call = Call.objects.get(id=call_id)
        except Call.DoesNotExist:
            return {"error": f"Call {call_id} not found."}

        summary = self._build_summary(call)

        return {
            "status": "captured",
            "call_id": call_id,
            "summary": summary,
            "delivered_to": "team_inbox",
            "message": "Message captured and delivered as a clean structured summary.",
        }

    def _build_summary(self, call: Call) -> dict:
        return {
            "caller_name":      call.caller_name,
            "callback_number":  call.callback_number,
            "reason_for_call":  call.reason,
            "full_message":     call.message,
            "received_at":      call.timestamp.isoformat(),
            "status":           call.status,
            "formatted_report": (
                f"\n{'='*50}\n"
                f"  FARI AI MESSAGE SUMMARY\n"
                f"{'='*50}\n"
                f"  Caller Name    : {call.caller_name}\n"
                f"  Callback Number: {call.callback_number}\n"
                f"  Reason         : {call.reason}\n"
                f"  Message        : {call.message}\n"
                f"  Received At    : {call.timestamp.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"{'='*50}\n"
            ),
        }


class AppointmentSchedulingService:
    """
    Service 4: Appointment Scheduling
    Checks Google Calendar availability and books confirmed meetings during the call.
    """

    # Simulated busy slots for demo purposes
    BUSY_SLOTS = [
        "2025-01-15 10:00",
        "2025-01-15 14:00",
        "2025-01-16 09:00",
    ]

    def check_availability(self, date: str) -> dict:
        available_slots = self._get_available_slots(date)
        return {
            "date": date,
            "available_slots": available_slots,
            "source": "Google Calendar (simulated)",
            "message": f"Found {len(available_slots)} available slots for {date}.",
        }

    def book_appointment(
        self,
        caller_name: str,
        caller_number: str,
        meeting_title: str,
        scheduled_at: str,
    ) -> dict:
        if scheduled_at in self.BUSY_SLOTS:
            return {
                "status": "conflict",
                "message": f"Slot {scheduled_at} is already booked. Please choose another time.",
                "available_slots": self._get_available_slots(scheduled_at.split(" ")[0]),
            }

        dt = datetime.datetime.strptime(scheduled_at, "%Y-%m-%d %H:%M")
        appointment = Appointment.objects.create(
            caller_name=caller_name,
            caller_number=caller_number,
            meeting_title=meeting_title,
            scheduled_at=dt,
            google_event_id=f"FARI-EVT-{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}",
            confirmed=True,
        )

        return {
            "status": "confirmed",
            "appointment_id": appointment.id,
            "meeting_title": meeting_title,
            "scheduled_at": scheduled_at,
            "caller_name": caller_name,
            "google_event_id": appointment.google_event_id,
            "message": "Meeting booked and confirmed. No back-and-forth emails. No double bookings.",
        }

    def list_appointments(self) -> list:
        appointments = Appointment.objects.all().order_by("scheduled_at")
        return [
            {
                "id": a.id,
                "caller_name": a.caller_name,
                "meeting_title": a.meeting_title,
                "scheduled_at": a.scheduled_at.isoformat(),
                "confirmed": a.confirmed,
                "google_event_id": a.google_event_id,
            }
            for a in appointments
        ]

    def _get_available_slots(self, date: str) -> list:
        all_slots = [
            f"{date} 09:00", f"{date} 10:00", f"{date} 11:00",
            f"{date} 13:00", f"{date} 14:00", f"{date} 15:00",
            f"{date} 16:00", f"{date} 17:00",
        ]
        return [s for s in all_slots if s not in self.BUSY_SLOTS]


class AgentConfigurationService:
    """
    Service 5: Agent Configuration
    Customize Fari's personality, voice, knowledge base, and call settings.
    """

    def get_config(self) -> dict:
        config = AgentConfig.objects.first()
        if not config:
            config = AgentConfig.objects.create()
        return {
            "id": config.id,
            "name": config.name,
            "voice": config.voice,
            "personality": config.personality,
            "knowledge_base": config.knowledge_base,
            "pronunciation_guide": config.pronunciation_guide,
            "call_recording": config.call_recording,
            "updated_at": config.updated_at.isoformat(),
        }

    def update_config(self, **kwargs) -> dict:
        config = AgentConfig.objects.first()
        if not config:
            config = AgentConfig.objects.create()

        allowed_fields = [
            "name", "voice", "personality",
            "knowledge_base", "pronunciation_guide", "call_recording",
        ]
        for field in allowed_fields:
            if field in kwargs:
                setattr(config, field, kwargs[field])
        config.save()

        return {
            "status": "updated",
            "config": self.get_config(),
            "message": "Agent configuration updated successfully from the no-code dashboard.",
        }


class ConversationTuningService:
    """
    Service 6: Conversation Tuning
    Define trigger phrases and response templates for instant apply.
    """

    def add_tuning(self, trigger_phrase: str, response_template: str) -> dict:
        tuning = ConversationTuning.objects.create(
            trigger_phrase=trigger_phrase,
            response_template=response_template,
            active=True,
        )
        return {
            "status": "created",
            "tuning_id": tuning.id,
            "trigger_phrase": trigger_phrase,
            "response_template": response_template,
            "message": "Conversation tuning rule applied instantly.",
        }

    def list_tunings(self) -> list:
        tunings = ConversationTuning.objects.filter(active=True)
        return [
            {
                "id": t.id,
                "trigger_phrase": t.trigger_phrase,
                "response_template": t.response_template,
                "active": t.active,
            }
            for t in tunings
        ]

    def match_response(self, user_input: str) -> dict:
        tunings = ConversationTuning.objects.filter(active=True)
        for tuning in tunings:
            if tuning.trigger_phrase.lower() in user_input.lower():
                return {
                    "matched": True,
                    "trigger": tuning.trigger_phrase,
                    "response": tuning.response_template,
                }
        return {
            "matched": False,
            "response": "I am sorry, I did not quite catch that. Could you please rephrase?",
        }

    def toggle_tuning(self, tuning_id: int, active: bool) -> dict:
        try:
            tuning = ConversationTuning.objects.get(id=tuning_id)
            tuning.active = active
            tuning.save()
            return {
                "status": "updated",
                "tuning_id": tuning_id,
                "active": active,
                "message": f"Tuning rule {'activated' if active else 'deactivated'}.",
            }
        except ConversationTuning.DoesNotExist:
            return {"error": f"Tuning rule {tuning_id} not found."}


# ─── Views ───────────────────────────────────────────────────────────────────

from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator


def json_response(data, status=200):
    return JsonResponse(data, status=status, json_dumps_params={"indent": 2})


@method_decorator(csrf_exempt, name="dispatch")
class CallAnsweringView(View):
    service = CallAnsweringService()

    def get(self, request):
        return json_response({"calls": self.service.list_calls()})

    def post(self, request):
        data = json.loads(request.body)
        result = self.service.answer_call(
            caller_name=data.get("caller_name", "Unknown"),
            callback_number=data.get("callback_number", ""),
            reason=data.get("reason", ""),
            message=data.get("message", ""),
        )
        return json_response(result, status=201)


@method_decorator(csrf_exempt, name="dispatch")
class SmartRoutingView(View):
    service = SmartCallRoutingService()

    def post(self, request):
        data = json.loads(request.body)
        result = self.service.route_call(
            call_id=data.get("call_id"),
            reason=data.get("reason", ""),
        )
        return json_response(result)


@method_decorator(csrf_exempt, name="dispatch")
class MessageCaptureView(View):
    service = MessageCaptureService()

    def get(self, request, call_id):
        result = self.service.capture_message(call_id=call_id)
        return json_response(result)


@method_decorator(csrf_exempt, name="dispatch")
class AppointmentView(View):
    service = AppointmentSchedulingService()

    def get(self, request):
        date = request.GET.get("date", datetime.date.today().isoformat())
        return json_response({
            "appointments": self.service.list_appointments(),
            "availability": self.service.check_availability(date),
        })

    def post(self, request):
        data = json.loads(request.body)
        result = self.service.book_appointment(
            caller_name=data.get("caller_name", "Unknown"),
            caller_number=data.get("caller_number", ""),
            meeting_title=data.get("meeting_title", "Meeting"),
            scheduled_at=data.get("scheduled_at", ""),
        )
        return json_response(result, status=201)


@method_decorator(csrf_exempt, name="dispatch")
class AgentConfigView(View):
    service = AgentConfigurationService()

    def get(self, request):
        return json_response(self.service.get_config())

    def post(self, request):
        data = json.loads(request.body)
        result = self.service.update_config(**data)
        return json_response(result)


@method_decorator(csrf_exempt, name="dispatch")
class ConversationTuningView(View):
    service = ConversationTuningService()

    def get(self, request):
        return json_response({"tunings": self.service.list_tunings()})

    def post(self, request):
        data = json.loads(request.body)
        if "user_input" in data:
            return json_response(self.service.match_response(data["user_input"]))
        if "tuning_id" in data and "active" in data:
            return json_response(
                self.service.toggle_tuning(data["tuning_id"], data["active"])
            )
        result = self.service.add_tuning(
            trigger_phrase=data.get("trigger_phrase", ""),
            response_template=data.get("response_template", ""),
        )
        return json_response(result, status=201)


def health_check(request):
    return json_response({
        "status": "online",
        "platform": "Fari AI",
        "company": "Gainsboro Infotech",
        "version": "1.0.0",
        "services": [
            "24/7 Call Answering",
            "Smart Call Routing",
            "Automatic Message Capture",
            "Appointment Scheduling",
            "Agent Configuration",
            "Conversation Tuning",
        ],
    })


# ─── URL Configuration ───────────────────────────────────────────────────────

from django.urls import path

urlpatterns = [
    path("",                                   health_check),
    path("api/health/",                        health_check),
    path("api/calls/",                         CallAnsweringView.as_view()),
    path("api/calls/route/",                   SmartRoutingView.as_view()),
    path("api/calls/<int:call_id>/message/",   MessageCaptureView.as_view()),
    path("api/appointments/",                  AppointmentView.as_view()),
    path("api/agent/config/",                  AgentConfigView.as_view()),
    path("api/conversation/tuning/",           ConversationTuningView.as_view()),
]


# ─── Demo Runner ─────────────────────────────────────────────────────────────

def run_demo():
    print("\n" + "="*60)
    print("  FARI AI PLATFORM — GAINSBORO INFOTECH")
    print("  Running Service Demos")
    print("="*60)

    # 1. Call Answering
    print("\n[1] 24/7 Call Answering Service")
    svc1 = CallAnsweringService()
    result = svc1.answer_call(
        caller_name="Rajesh Kumar",
        callback_number="+91-9876543210",
        reason="Billing inquiry",
        message="I have a question about my last invoice.",
    )
    print(f"  Status     : {result['status']}")
    print(f"  Call ID    : {result['call_id']}")
    print(f"  Greeting   : {result['greeting'][:60]}...")

    # 2. Smart Call Routing
    print("\n[2] Smart Call Routing Service")
    svc2 = SmartCallRoutingService()
    result2 = svc2.route_call(call_id=result["call_id"], reason="billing inquiry")
    print(f"  Routed To  : {result2['routed_to']}")
    print(f"  Method     : {result2['method'].upper()}")
    print(f"  Category   : {result2['category']}")

    # 3. Message Capture
    print("\n[3] Automatic Message Capture Service")
    svc3 = MessageCaptureService()
    result3 = svc3.capture_message(call_id=result["call_id"])
    print(result3["summary"]["formatted_report"])

    # 4. Appointment Scheduling
    print("\n[4] Appointment Scheduling Service")
    svc4 = AppointmentSchedulingService()
    avail = svc4.check_availability("2025-01-20")
    print(f"  Available Slots: {avail['available_slots'][:3]}")
    booking = svc4.book_appointment(
        caller_name="Priya Sharma",
        caller_number="+91-9123456789",
        meeting_title="Product Demo Call",
        scheduled_at="2025-01-20 11:00",
    )
    print(f"  Booking Status : {booking['status']}")
    print(f"  Meeting        : {booking['meeting_title']} at {booking['scheduled_at']}")
    print(f"  Event ID       : {booking['google_event_id']}")

    # 5. Agent Configuration
    print("\n[5] Agent Configuration Service")
    svc5 = AgentConfigurationService()
    update = svc5.update_config(
        name="Fari",
        voice="warm-female",
        personality="Professional, empathetic, and solution focused.",
        call_recording=True,
    )
    print(f"  Agent Name : {update['config']['name']}")
    print(f"  Voice      : {update['config']['voice']}")
    print(f"  Recording  : {update['config']['call_recording']}")

    # 6. Conversation Tuning
    print("\n[6] Conversation Tuning Service")
    svc6 = ConversationTuningService()
    svc6.add_tuning(
        trigger_phrase="office hours",
        response_template="Our office is open Monday to Friday, 9 AM to 6 PM IST. I am available 24/7 to assist you.",
    )
    svc6.add_tuning(
        trigger_phrase="speak to human",
        response_template="Of course! I am connecting you to a team member right away. Please hold for a moment.",
    )
    match = svc6.match_response("Can I speak to a human please?")
    print(f"  Trigger    : {match.get('trigger', 'N/A')}")
    print(f"  Response   : {match['response'][:80]}...")

    print("\n" + "="*60)
    print("  ALL SERVICES OPERATIONAL")
    print("  Server running at http://127.0.0.1:8000/")
    print("  API Endpoints:")
    print("    GET  /api/health/")
    print("    GET  /api/calls/")
    print("    POST /api/calls/")
    print("    POST /api/calls/route/")
    print("    GET  /api/calls/<id>/message/")
    print("    GET  /api/appointments/")
    print("    POST /api/appointments/")
    print("    GET  /api/agent/config/")
    print("    POST /api/agent/config/")
    print("    GET  /api/conversation/tuning/")
    print("    POST /api/conversation/tuning/")
    print("="*60 + "\n")


# ─── Entry Point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\nSetting up Fari AI Platform...")
    create_tables()
    run_demo()

    from django.core.management import call_command
    from django.test.utils import setup_test_environment
    call_command("runserver", "0.0.0.0:8000", use_reloader=False)
