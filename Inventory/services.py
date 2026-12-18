from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from .models import Batch, Issue, Medicine, Purchase, Supplier, Transaction


class StockError(Exception):
  """Raised when a stock operation fails validation or business rules."""


def _validate_positive_int(value, label="Quantity"):
  try:
    qty = int(value)
  except (TypeError, ValueError):
    raise StockError(f"{label}: enter a valid whole number.")
  if qty <= 0:
    raise StockError(f"{label}: enter a quantity greater than zero.")
  return qty


@transaction.atomic
def record_purchase(
    *,
    medicine_id,
    batch_number,
    manufacture_date,
    expiry_date,
    quantity,
    purchase_price,
    selling_price=None,
    supplier_id=None,
    purchase_date=None,
    user=None,
    remark="",
):
  qty = _validate_positive_int(quantity, "Purchase quantity")
  purchase_price = Decimal(str(purchase_price))
  if purchase_price <= 0:
    raise StockError("Enter a purchase price greater than zero.")
  if expiry_date <= manufacture_date:
    raise StockError("Expiry date must be after the manufacture date.")

  clean_batch_no = batch_number.strip()
  if not clean_batch_no:
    raise StockError("Batch number is required.")

  medicine = Medicine.objects.get(pk=medicine_id)
  supplier = (
      Supplier.objects.filter(pk=supplier_id).first() if supplier_id else None
  )
  parsed_selling = (
      Decimal(str(selling_price)) if selling_price is not None else None
  )

  batch, created = Batch.objects.select_for_update().get_or_create(
      medicine=medicine,
      batch_number=clean_batch_no,
      defaults={
          "supplier": supplier,
          "manufacture_date": manufacture_date,
          "expiry_date": expiry_date,
          "quantity": 0,
          "purchase_price": purchase_price,
          "selling_price": parsed_selling,
      },
  )

  if not created:
    if supplier is not None:
      batch.supplier = supplier
    batch.manufacture_date = manufacture_date
    batch.expiry_date = expiry_date
    batch.purchase_price = purchase_price
    if parsed_selling is not None:
      batch.selling_price = parsed_selling

  batch.quantity += qty
  batch.save()

  purchase_record = None
  if supplier is not None:
    purchase_record = Purchase.objects.create(
        supplier=supplier,
        medicine=medicine,
        batch=batch,
        batch_number=batch.batch_number,
        manufacture_date=manufacture_date,
        expiry_date=expiry_date,
        quantity=qty,
        purchase_price=purchase_price,
        selling_price=parsed_selling,
        purchase_date=purchase_date or timezone.localdate(),
        remarks=remark,
    )

  txn = Transaction.objects.create(
      medicine=medicine,
      batch=batch,
      transaction_type="purchase",
      quantity=qty,
      user=str(user) if user else None,
      remark=remark,
  )
  return batch, txn, purchase_record


@transaction.atomic
def record_sale(
    *,
    batch_id,
    quantity,
    customer_name="",
    user=None,
    remark="",
):
  qty = _validate_positive_int(quantity, "Sale quantity")

  batch = (
      Batch.objects.select_for_update()
      .select_related("medicine")
      .get(pk=batch_id)
  )

  if batch.quantity < qty:
    raise StockError(
        f"Insufficient stock for batch {batch.batch_number}. "
        f"Available stock: {batch.quantity}, Requested stock: {qty}."
    )

  batch.quantity -= qty
  batch.save()

  Issue.objects.create(
      medicine=batch.medicine,
      batch=batch,
      quantity=qty,
      customer_name=customer_name,
      remarks=remark,
  )

  txn = Transaction.objects.create(
      medicine=batch.medicine,
      batch=batch,
      transaction_type="sale",
      quantity=qty,
      user=str(user) if user else None,
      remark=remark,
  )
  return batch, txn


@transaction.atomic
def record_return(
    *,
    batch_id,
    quantity,
    user=None,
    remark="",
):
  qty = _validate_positive_int(quantity, "Return quantity")

  batch = (
      Batch.objects.select_for_update()
      .select_related("medicine")
      .get(pk=batch_id)
  )

  batch.quantity += qty
  batch.save()

  txn = Transaction.objects.create(
      medicine=batch.medicine,
      batch=batch,
      transaction_type="return",
      quantity=qty,
      user=str(user) if user else None,
      remark=remark,
  )
  return batch, txn


def get_expiry_status(expiry_date, near_expiry_days=30):
  days_left = (expiry_date - timezone.localdate()).days
  if days_left < 0:
    return "EXPIRED", days_left
  if days_left <= near_expiry_days:
    return "NEAR_EXPIRY", days_left
  return "NORMAL", days_left