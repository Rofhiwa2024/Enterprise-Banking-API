from fastapi import HTTPException, status


class BankingException(HTTPException):
    def __init__(self, detail: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        super().__init__(status_code=status_code, detail=detail)


class InsufficientFundsException(BankingException):
    def __init__(self):
        super().__init__(
            "Insufficient funds for this transfer", status.HTTP_400_BAD_REQUEST
        )


class UserNotFoundException(BankingException):
    def __init__(self):
        super().__init__("User not found", status.HTTP_404_NOT_FOUND)


class AccountNotFoundException(BankingException):
    def __init__(self):
        super().__init__("Account not found", status.HTTP_404_NOT_FOUND)


class TransferToSelfException(BankingException):
    def __init__(self):
        super().__init__(
            "Cannot transfer to your own account", status.HTTP_400_BAD_REQUEST
        )
