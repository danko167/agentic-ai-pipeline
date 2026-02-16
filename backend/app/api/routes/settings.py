from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import Setting
from app.schemas.settings import SettingsItem, SettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=SettingsItem)
def get_settings(db: Session = Depends(get_db)):
    storage_row = db.get(Setting, "storage_location")
    lookback_row = db.get(Setting, "m365_sync_lookback_hours")

    storage_value = storage_row.value if storage_row else None
    lookback_value = None
    if lookback_row and lookback_row.value:
        try:
            lookback_value = int(lookback_row.value)
        except ValueError:
            lookback_value = None

    return SettingsItem(
        storage_location=storage_value,
        m365_sync_lookback_hours=lookback_value,
    )


@router.put("", response_model=SettingsItem)
def update_settings(payload: SettingsUpdate, db: Session = Depends(get_db)):
    updates = payload.model_dump(exclude_unset=True)

    if "storage_location" in updates:
        key = "storage_location"
        value = (updates.get("storage_location") or "").strip()

        row = db.get(Setting, key)
        if not value:
            if row:
                db.delete(row)
            updates["storage_location"] = None
        else:
            if row:
                row.value = value
            else:
                row = Setting(key=key, value=value)
                db.add(row)
            updates["storage_location"] = value

    if "m365_sync_lookback_hours" in updates:
        key = "m365_sync_lookback_hours"
        lookback = updates.get("m365_sync_lookback_hours")

        row = db.get(Setting, key)
        if lookback is None:
            if row:
                db.delete(row)
        else:
            if lookback < 1 or lookback > 48:
                raise HTTPException(
                    status_code=400,
                    detail="m365_sync_lookback_hours must be between 1 and 48",
                )
            if row:
                row.value = str(lookback)
            else:
                db.add(Setting(key=key, value=str(lookback)))


    db.commit()

    return get_settings(db)
