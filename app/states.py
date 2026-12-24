"""Модель состояний заявки: паттерн «Состояние» (один класс на состояние)."""
from app.errors import Conflict, Forbidden, Unprocessable
from app.models import PassRequest
from app.schemas import ActionRequest

EDITABLE = (
    "visitor_name", "visitor_document", "visitor_organization", "purpose",
    "access_zone", "visit_date_from", "visit_date_to",
)
MAX_DAYS_WITHOUT_APPROVAL = 3


def needs_approval(item: PassRequest) -> bool:
    days = (item.visit_date_to - item.visit_date_from).days + 1
    return item.access_zone == "restricted" or days > MAX_DAYS_WITHOUT_APPROVAL


def require_comment(data: ActionRequest) -> None:
    if not data.comment:
        raise Unprocessable("Для этого действия обязателен комментарий")


class State:
    code: str
    # действие -> роль, имеющая право его выполнить
    actions: dict[str, str] = {}
    # действие -> поля тела запроса, которые оно может менять
    fields: dict[str, tuple[str, ...]] = {}

    def available(self, item: PassRequest, role: str) -> list[str]:
        return [action for action, owner in self.actions.items() if owner == role]

    def handle(self, item: PassRequest, action: str, role: str, data: ActionRequest) -> None:
        if action not in self.actions:
            raise Conflict(f"Действие '{action}' недопустимо в состоянии '{self.code}'")
        if self.actions[action] != role:
            raise Forbidden(f"Роль '{role}' не может выполнить действие '{action}'")
        if action not in self.available(item, role):
            raise Conflict(f"Действие '{action}' уже выполнено: проверка этой ветви завершена")
        changed = data.model_fields_set - {"comment"}
        if extra := changed - set(self.fields.get(action, ())):
            raise Unprocessable(f"Поля нельзя изменить этим действием: {', '.join(sorted(extra))}")
        for name in changed:
            value = getattr(data, name)
            if value is None and name != "visitor_organization":
                raise Unprocessable(f"Поле '{name}' не может быть пустым")
            setattr(item, name, value)
        getattr(self, f"do_{action}")(item, data)


class Cancellable(State):
    def do_cancel(self, item, data):
        item.status = "cancelled"


class Draft(Cancellable):
    code = "draft"
    actions = {"submit": "host", "cancel": "host"}
    fields = {"submit": EDITABLE}

    def do_submit(self, item, data):
        if item.visit_date_to < item.visit_date_from:
            raise Unprocessable("visit_date_to не может быть раньше visit_date_from")
        item.status = "on_review"


class Revision(Draft):
    code = "revision"


class OnReview(Cancellable):
    code = "on_review"
    actions = {"accept": "bureau", "return_for_revision": "bureau", "cancel": "host"}

    def do_accept(self, item, data):
        item.security_result = item.document_result = "pending"
        item.status = "on_check"

    def do_return_for_revision(self, item, data):
        require_comment(data)
        item.status = "revision"


class OnCheck(Cancellable):
    """Две параллельные ветви: проверка безопасности и проверка документа."""

    code = "on_check"
    actions = {
        "security_pass": "security", "security_fail": "security",
        "document_pass": "bureau", "document_fail": "bureau",
        "cancel": "host",
    }

    def available(self, item, role):
        # действия уже завершённой ветви повторно недоступны
        return [
            action for action in super().available(item, role)
            if action == "cancel" or getattr(item, f"{action.split('_')[0]}_result") == "pending"
        ]

    def _join(self, item):
        results = (item.security_result, item.document_result)
        if "pending" in results:
            return
        if "failed" in results:
            item.status = "rejected"
        elif needs_approval(item):
            item.status = "on_approval"
        else:
            item.status = "approved"

    def do_security_pass(self, item, data):
        item.security_result = "passed"
        self._join(item)

    def do_security_fail(self, item, data):
        require_comment(data)
        item.security_result = "failed"
        self._join(item)

    def do_document_pass(self, item, data):
        item.document_result = "passed"
        self._join(item)

    def do_document_fail(self, item, data):
        require_comment(data)
        item.document_result = "failed"
        self._join(item)


class OnApproval(Cancellable):
    code = "on_approval"
    actions = {"approve": "security", "reject": "security", "cancel": "host"}

    def do_approve(self, item, data):
        item.status = "approved"

    def do_reject(self, item, data):
        require_comment(data)
        item.status = "rejected"


class Approved(Cancellable):
    code = "approved"
    actions = {"issue": "bureau", "expire": "system", "cancel": "host"}
    fields = {"issue": ("badge_number",)}

    def do_issue(self, item, data):
        if not item.badge_number:
            raise Unprocessable("Для выдачи пропуска укажите badge_number")
        item.status = "issued"

    def do_expire(self, item, data):
        item.status = "expired"


class Issued(State):
    code = "issued"
    actions = {"return_pass": "bureau"}

    def do_return_pass(self, item, data):
        item.status = "completed"


class Completed(State):
    code = "completed"


class Rejected(State):
    code = "rejected"


class Expired(State):
    code = "expired"


class Cancelled(State):
    code = "cancelled"


STATES: dict[str, type[State]] = {
    cls.code: cls
    for cls in (Draft, Revision, OnReview, OnCheck, OnApproval, Approved,
                Issued, Completed, Rejected, Expired, Cancelled)
}


def state_for(status: str) -> State:
    return STATES[status]()
