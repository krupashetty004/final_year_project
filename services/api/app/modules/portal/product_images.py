"""Private merchant writes and public reads for published catalogue photos."""
from io import BytesIO
import os
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.database.session import get_db
from app.modules.auth.router import current_user
from app.modules.commerce.router import transact
from app.modules.pricing.merchant_live import authorized_inventory


router = APIRouter(tags=["catalogue images"])
ROOT = Path(os.environ.get("RETAIL_CATALOGUE_IMAGE_DIR",
                          Path(__file__).resolve().parents[5] / "ml" / "artifacts" / "catalogue-images"))
PREFIX = "catalogue-local/"
MAX_UPLOAD = 5 * 1024 * 1024


def normalize_photo(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data)) as original:
            if original.format not in {"JPEG", "PNG", "WEBP"} or original.width * original.height > 16_000_000:
                raise ValueError("Choose a JPEG, PNG or WebP image up to 16 megapixels")
            photo = ImageOps.exif_transpose(original)
            photo.thumbnail((1100, 1100))
            output = BytesIO()
            photo.convert("RGB").save(output, format="WEBP", quality=82)
            return output.getvalue()
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise ValueError("The file could not be decoded as a product photo") from exc


def remove_metadata(db, item):
    return db.execute(text("""DELETE FROM public.product_images WHERE product_id=:product AND store_id=:store
        AND NOT is_reference AND storage_path LIKE 'catalogue-local/%' RETURNING id"""),
        {"product":item["product_id"],"store":item["store_id"]}).scalars().all()


def write_photo(db, user, inventory_id, photo):
    new_id = uuid4()
    ROOT.mkdir(parents=True, exist_ok=True)
    filename = ROOT / f"{new_id}.webp"
    path = f"/catalogue/images/{new_id}"
    with filename.open("xb") as target:
        target.write(photo)
    def change():
        item = authorized_inventory(db,user,inventory_id,True)
        removed = remove_metadata(db,item)
        db.execute(text("""INSERT INTO public.product_images
          (id,product_id,store_id,image_url,storage_path,is_reference)
          VALUES(:id,:product,:store,:url,:path,false)"""),{"id":new_id,"product":item["product_id"],
          "store":item["store_id"],"url":path,"path":f"{PREFIX}{new_id}.webp"})
        return removed
    try:
        old = transact(db,change)
    except Exception:
        filename.unlink(missing_ok=True)
        raise
    cleanup(old)
    return {"image_path":path}


def cleanup(ids):
    for image_id in ids:
        try:
            (ROOT / f"{image_id}.webp").unlink(missing_ok=True)
        except OSError:
            # The removed metadata makes the file inaccessible through the API.
            pass


@router.put("/merchant/inventory/{inventory_id}/photo")
async def upload_photo(inventory_id:UUID,request:Request,user=Depends(current_user),db:Session=Depends(get_db)):
    if user.role not in ("owner","admin"):
        raise HTTPException(403,"Role not authorized")
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw)+len(chunk)>MAX_UPLOAD:
            raise HTTPException(413,"Photo must be 5 MB or smaller")
        raw.extend(chunk)
    try:
        photo = await run_in_threadpool(normalize_photo,bytes(raw))
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc
    return await run_in_threadpool(write_photo,db,user,inventory_id,photo)


@router.delete("/merchant/inventory/{inventory_id}/photo")
def delete_photo(inventory_id:UUID,user=Depends(current_user),db:Session=Depends(get_db)):
    def change():
        return remove_metadata(db,authorized_inventory(db,user,inventory_id,True))
    cleanup(transact(db,change))
    return {"removed":True}

@router.get("/merchant/inventory/{inventory_id}/photo")
def own_photo(inventory_id:UUID,user=Depends(current_user),db:Session=Depends(get_db)):
    item=transact(db,lambda:authorized_inventory(db,user,inventory_id))
    photo_id=db.execute(text("""SELECT id FROM public.product_images
        WHERE product_id=:product AND store_id=:store AND NOT is_reference
        AND storage_path LIKE 'catalogue-local/%' ORDER BY created_at_utc DESC,id DESC LIMIT 1"""),
        {"product":item["product_id"],"store":item["store_id"]}).scalar_one_or_none()
    if photo_id is None or not (ROOT / f"{photo_id}.webp").is_file():
        raise HTTPException(404,"Photo not available")
    return FileResponse(ROOT / f"{photo_id}.webp",media_type="image/webp")


@router.get("/catalogue/images/{image_id}")
def published_photo(image_id:UUID,db:Session=Depends(get_db)):
    visible = db.execute(text("""SELECT EXISTS(SELECT 1 FROM public.product_images p
      JOIN public.store_inventory i ON i.store_id=p.store_id AND i.product_id=p.product_id
      JOIN public.stores s ON s.id=i.store_id
      WHERE p.id=:id AND p.storage_path=:path AND NOT p.is_reference AND i.is_listed AND s.is_verified)"""),
      {"id":image_id,"path":f"{PREFIX}{image_id}.webp"}).scalar_one()
    path = ROOT / f"{image_id}.webp"
    if not visible or not path.is_file():
        raise HTTPException(404,"Photo not available")
    return FileResponse(path,media_type="image/webp",headers={"Cache-Control":"public, max-age=300"})
