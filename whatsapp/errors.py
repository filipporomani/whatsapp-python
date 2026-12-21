

class Handler(Exception):
    def __init__(self, error: dict):
        self.error = error


class FlowValidationError(Handler):
    """Raised (``strict=True``) when a Flows API response has ``validation_errors``."""

    def __init__(self, errors: list, flow_id: str | None = None):
        self.errors = list(errors)
        self.flow_id = flow_id
        parts = []
        for e in self.errors[:3]:
            if isinstance(e, dict):
                where = e.get("path") or ""
                if e.get("line_start") is not None:
                    where = f"{where}:{e['line_start']}" if where else f"line {e['line_start']}"
                msg = str(e.get("message") or e.get("error") or "validation error")
                parts.append(f"{msg} ({where})" if where else msg)
            else:
                parts.append(str(e))
        more = f" (+{len(self.errors) - 3} more)" if len(self.errors) > 3 else ""
        message = "Flow validation failed: " + "; ".join(parts) + more
        super().__init__({"message": message, "validation_errors": self.errors, "flow_id": flow_id})
        Exception.__init__(self, message)

    def __str__(self) -> str:
        return str(self.args[0]) if self.args else ""


class AuthException(Exception):  # invoked by code 0
    pass


class MethodException(AuthException):  # invoked by code 3
    pass


class ForbiddenException(AuthException):  # invoked by codes 10, 200-299
    pass


class ExpiredTokenException(AuthException):  # invoked by code 190
    pass


class ThrottlingException(Exception):  # Category exception
    pass


class RateLimitException(ThrottlingException):  # invoked by code 4
    pass


class UserRateLimitException(ThrottlingException):  # invoked by code 80007
    pass


class AppRateLimitException(ThrottlingException):  # invoked by code 130429
    pass


class SpamException(ThrottlingException):  # invoked by code 131048
    pass


class CoupleRateLimitException(ThrottlingException):  # invoked by code 131056
    pass


class RegistrationRateLimitException(ThrottlingException):  # invoked by code 133016
    pass


class IntegrityException(Exception):  # Category exception
    pass


class RulesViolationException(IntegrityException):  # invoked by code 368
    pass


class GeoRestrictionException(IntegrityException):  # invoked by code 130497
    pass


class BlockedAccountException(IntegrityException):  # invoked by code 131031
    pass


# Generic exceptions
class UnknownAPIException(Exception):  # invoked by code 1
    pass


class ServiceUnavailableException(Exception):  # invoked by codes 2, 131016
    pass


class WrongPhoneNumberException(Exception):  # invoked by code 33
    pass


class InvalidParameterException(Exception):  # invoked by code 100
    pass


class UserBlockedException(Exception):  # invoked by code 130403
    pass


class ExperimentalNumberException(Exception):  # invoked by code 130472
    pass


class UnknownErrorException(Exception):  # invoked by code 131000
    pass


class AccessDeniedException(Exception):  # invoked by code 131005
    pass


class RequiredParameterMissingException(Exception):  # invoked by code 131008
    pass


class InvalidParameterTypeException(Exception):  # invoked by code 131009
    pass


class SamePhoneNumberException(Exception):  # invoked by code 131021
    pass


class DeliveryFailureException(Exception):  # invoked by code 131026
    pass


class DisplayNameApprovalException(Exception):  # invoked by code 131037
    pass


class PaymentFailureException(Exception):  # invoked by code 131042
    pass


class PhoneRegistrationFailureException(Exception):  # invoked by code 131045
    pass


class ChatExpiredException(Exception):  # invoked by code 131047
    pass


class MetaDeliveryFailureException(Exception):  # invoked by code 131049
    pass


class MarketingOptOutException(Exception):  # invoked by code 131050
    pass


class UnsupportedMessageTypeException(Exception):  # invoked by code 131051
    pass


class MediaDownloadFailureException(Exception):  # invoked by code 131052
    pass


class MediaLoadFailureException(Exception):  # invoked by code 131053
    pass


class MarketingMethodNotAllowedException(Exception):  # invoked by code 131055
    pass


class MaintenanceException(Exception):  # invoked by code 131057
    pass


class MarketingTemplatesDisabledException(Exception):  # invoked by code 131063
    pass


class TemplateClassificationLimitException(ThrottlingException):  # invoked by code 131064
    pass


class ParameterNumberMismatchException(Exception):  # invoked by code 132000
    pass


class ModelNotFoundException(Exception):  # invoked by code 132001
    pass


class TextTooLongException(Exception):  # invoked by code 132005
    pass


class CharacterFormatException(Exception):  # invoked by code 132007
    pass


class WrongParameterFormatException(Exception):  # invoked by code 132012
    pass


class PausedTemplateException(Exception):  # invoked by code 132015
    pass


class DisabledTemplateException(Exception):  # invoked by code 132016
    pass


class TemplateValidationException(Exception):  # invoked by code 132018
    pass


class StreamBlockedException(Exception):  # invoked by code 132068
    pass


class StreamThrottlingException(Exception):  # invoked by code 132069
    pass


class FailedToRevertRegistrationException(Exception):  # invoked by code 133000
    pass


class ServerTemporaryUnavailableException(Exception):  # invoked by code 133004
    pass


class MFAPinIncorrectException(Exception):  # invoked by code 133005
    pass


class PhoneVerificationRequiredException(Exception):  # invoked by code 133006
    pass


class TooManyPinAttemptsException(Exception):  # invoked by code 133008
    pass


class TooFastPinAttemptsException(Exception):  # invoked by code 133009
    pass


class UnregisteredNumberException(Exception):  # invoked by code 133010
    pass


class RetryLaterException(Exception):  # invoked by code 133015
    pass


class PaymentsTermsException(Exception):  # invoked by code 134011
    pass


class MarketingMessagesOnlyException(Exception):  # invoked by code 134100
    pass


class TemplateSyncingException(Exception):  # invoked by code 134101
    pass


class TemplateUnavailableException(Exception):  # invoked by code 134102
    pass


class GenericUserException(Exception):  # invoked by code 135000
    pass


# --- Codes added after auditing the error-codes reference ------------------
# https://developers.facebook.com/docs/whatsapp/cloud-api/support/error-codes
# (17/32/613 are the generic Graph API rate-limit codes, see
# https://developers.facebook.com/docs/graph-api/overview/rate-limiting)
class AccessTokenMissingException(AuthException):  # invoked by code 104
    """No/invalid access token on the request (docs: 'Other endpoints may return 190 or 104')."""


class UserRequestLimitException(ThrottlingException):  # invoked by code 17
    """Graph API: user request limit reached."""


class PageRequestLimitException(ThrottlingException):  # invoked by code 32
    """Graph API: page-level request limit reached."""


class CustomRateLimitException(ThrottlingException):  # invoked by code 613
    """Graph API: custom (endpoint specific) rate limit reached."""


class WabaCallRateLimitException(ThrottlingException):  # invoked by code 80008
    """Too many calls to this WhatsApp Business Account (message-template edge)."""


class RecipientNotInAllowedListException(Exception):  # invoked by code 131030
    """The sender's (test number) recipient list does not include the recipient."""


class SenderNotTestNumberException(Exception):  # invoked by code 131032
    """WhatsApp cannot validate the sender as a test phone number."""


class MessageNotDeliveredException(MetaDeliveryFailureException):  # invoked by code 131066
    """Marketing message not delivered (template quality / price); successor of 131049."""


class DuplicateOnboardingRequestException(Exception):  # invoked by code 1752041
    """The client has already been invited to onboard by a partner."""


class TemplateInsightsException(Exception):  # invoked by codes 200005-200007
    """Template insights unavailable / cannot be disabled / not enabled."""


class TemplateStatusUnchangeableException(TemplateValidationException):  # 2388039
    pass


class TemplateLimitExceededException(TemplateValidationException):  # 2388019
    pass


class TemplateCharacterLimitException(TemplateValidationException):  # 2388040
    pass


class TemplateHeaderFormatException(TemplateValidationException):  # 2388047
    pass


class TemplateBodyFormatException(TemplateValidationException):  # 2388072
    pass


class TemplateFooterFormatException(TemplateValidationException):  # 2388073
    pass


class TemplateParameterRatioException(TemplateValidationException):  # 2388293
    pass


class TemplateEdgeParameterException(TemplateValidationException):  # 2388299
    """Variables at the very start or end of the template are not allowed."""


class PhoneMigrationException(Exception):  # invoked by codes 2388012, 2388091, 2388093, 2388103
    pass


class MaintenanceModeException(MaintenanceException):  # invoked by code 2494100
    pass


class SyncRequestException(Exception):  # invoked by codes 2593107, 2593108
    """Contacts/history synchronization limit or time-window violation."""


class OboException(Exception):  # invoked by codes 2593079, 2593085
    """OBO account mobility / ownership transfer error."""


# Aliases with accurate names for historically misleading classes (the old
# names stay valid and are the same objects).
PolicyViolationException = CharacterFormatException  # 132007: template policy violation
MediaUploadFailureException = MediaLoadFailureException  # 131053: media upload failed
ThroughputRateLimitException = AppRateLimitException  # 130429: Cloud API throughput reached
WabaRateLimitException = UserRateLimitException  # 80007: WABA rate limit
DeletedPhoneNumberException = WrongPhoneNumberException  # 33: deleted/unknown phone number
PermissionException = MethodException  # 3: capability or permissions issue
InvalidParameterValueException = InvalidParameterTypeException  # 131009: invalid value


pairings = {
    0: AuthException,
    1: UnknownAPIException,
    2: ServiceUnavailableException,
    3: MethodException,
    4: RateLimitException,
    10: ForbiddenException,
    33: WrongPhoneNumberException,
    100: InvalidParameterException,
    190: ExpiredTokenException,
    200: ForbiddenException,
    368: RulesViolationException,
    80007: UserRateLimitException,
    130403: UserBlockedException,
    130429: AppRateLimitException,
    130472: ExperimentalNumberException,
    130497: GeoRestrictionException,
    131000: UnknownErrorException,
    131005: AccessDeniedException,
    131008: RequiredParameterMissingException,
    131009: InvalidParameterTypeException,
    131016: ServiceUnavailableException,
    131021: SamePhoneNumberException,
    131026: DeliveryFailureException,
    131031: BlockedAccountException,
    131037: DisplayNameApprovalException,
    131042: PaymentFailureException,
    131045: PhoneRegistrationFailureException,
    131047: ChatExpiredException,
    131048: SpamException,
    131049: MetaDeliveryFailureException,
    131050: MarketingOptOutException,
    131051: UnsupportedMessageTypeException,
    131052: MediaDownloadFailureException,
    131053: MediaLoadFailureException,
    131055: MarketingMethodNotAllowedException,
    131056: CoupleRateLimitException,
    131057: MaintenanceException,
    131063: MarketingTemplatesDisabledException,
    131064: TemplateClassificationLimitException,
    132000: ParameterNumberMismatchException,
    132001: ModelNotFoundException,
    132005: TextTooLongException,
    132007: CharacterFormatException,
    132012: WrongParameterFormatException,
    132015: PausedTemplateException,
    132016: DisabledTemplateException,
    132018: TemplateValidationException,
    132068: StreamBlockedException,
    132069: StreamThrottlingException,
    133000: FailedToRevertRegistrationException,
    133004: ServerTemporaryUnavailableException,
    133005: MFAPinIncorrectException,
    133006: PhoneVerificationRequiredException,
    133008: TooManyPinAttemptsException,
    133009: TooFastPinAttemptsException,
    133010: UnregisteredNumberException,
    133015: RetryLaterException,
    133016: RegistrationRateLimitException,
    134011: PaymentsTermsException,
    134100: MarketingMessagesOnlyException,
    134101: TemplateSyncingException,
    134102: TemplateUnavailableException,
    135000: GenericUserException,
    17: UserRequestLimitException,
    32: PageRequestLimitException,
    104: AccessTokenMissingException,
    613: CustomRateLimitException,
    80008: WabaCallRateLimitException,
    131030: RecipientNotInAllowedListException,
    131032: SenderNotTestNumberException,
    131066: MessageNotDeliveredException,
    200005: TemplateInsightsException,
    200006: TemplateInsightsException,
    200007: TemplateInsightsException,
    1752041: DuplicateOnboardingRequestException,
    2388012: PhoneMigrationException,
    2388019: TemplateLimitExceededException,
    2388039: TemplateStatusUnchangeableException,
    2388040: TemplateCharacterLimitException,
    2388047: TemplateHeaderFormatException,
    2388072: TemplateBodyFormatException,
    2388073: TemplateFooterFormatException,
    2388091: PhoneMigrationException,
    2388093: PhoneMigrationException,
    2388103: PhoneMigrationException,
    2388293: TemplateParameterRatioException,
    2388299: TemplateEdgeParameterException,
    2494100: MaintenanceModeException,
    2593079: OboException,
    2593085: OboException,
    2593107: SyncRequestException,
    2593108: SyncRequestException,
}


def _details(data: dict) -> dict:
    """Error payload attached to every raised exception.

    ``error`` and ``code`` are the historical keys; ``subcode``,
    ``user_message``, ``user_title`` and ``fbtrace_id`` are added when Meta
    sends them, because the generic ``message`` is often just "Invalid parameter".
    """
    err = data["error"]
    details = {"error": err.get("message"), "code": err["code"]}
    for key, source in (
        ("subcode", "error_subcode"),
        ("user_title", "error_user_title"),
        ("user_message", "error_user_msg"),
        ("fbtrace_id", "fbtrace_id"),
    ):
        if err.get(source) is not None:
            details[key] = err[source]
    error_data = err.get("error_data")
    if isinstance(error_data, dict) and error_data.get("details") is not None:
        details["details"] = error_data["details"]
    return details


class Handle:
    """Raise the typed exception matching a Graph API error payload.

    Always raises: a payload that does not look like a Graph API error (for
    example a proxy's HTML error page) raises :class:`Handler` instead of
    being silently returned as if the call had succeeded.
    """

    def __init__(self, data: dict) -> None:
        try:
            code = data["error"]["code"]
            details = _details(data)
        except (KeyError, TypeError):
            raise Handler({"error": "Unexpected response from the Graph API", "code": None, "raw": data}) from None
        if code in pairings:
            raise pairings[code](details)
        if code in range(200, 300):
            raise ForbiddenException(details)
        raise Handler(details)
