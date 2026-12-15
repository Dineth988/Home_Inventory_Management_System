from pydantic import BaseModel


class UserResponse(BaseModel):
    user_id: int
    fname: str
    lname: str
    email: str
    created_at: str
    updated_at: str
