from pydantic import BaseModel, Field


class PushKeys(BaseModel):
    p256dh: str = Field(..., min_length=10, max_length=255)
    auth: str = Field(..., min_length=6, max_length=255)


class PushSubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=2000)
    keys: PushKeys
    match_id: str = Field(default="demo", max_length=64)
    notify_wickets: bool = True
    notify_innings: bool = True


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=2000)


class PushPreferencesRequest(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=2000)
    notify_wickets: bool = True
    notify_innings: bool = True


class VapidPublicKeyResponse(BaseModel):
    enabled: bool
    public_key: str
