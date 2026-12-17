class ReviewError(Exception): pass
class ValidationError(ReviewError): pass
class ContradictoryAnswer(ValidationError): pass
class StateTransitionError(ReviewError): pass
class GateError(ReviewError): pass
class LedgerIntegrityError(ReviewError): pass
