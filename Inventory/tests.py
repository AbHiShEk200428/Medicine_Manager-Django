from django.test import TestCase

# Create your tests here.

from django.test import TestCase

# Create your tests here.

from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from Inventory.models import Batch, Medicine, Supplier, Transaction
from Inventory.services import (
    StockError,
    get_expiry_status,
    record_purchase,
    record_return,
    record_sale,
)


class StockServiceTests(TestCase):

  def setUp(self):
    self.today = timezone.localdate()
    self.supplier = Supplier.objects.create(
        supplier_name="MedLine Pharma",
        contact_person="Meera Nair",
        phone="9447000000",
        email="medline@example.com",
        address="Kochi",
        gst_number="32AABCM5678E1Z9",
    )
    self.medicine = Medicine.objects.create(
        name="Cetirizine",
        generic_name="Cetirizine HCl",
        category="Antihistamine",
        manufacturer="SunCare",
        dosage_form="Tablet",
        strength="10mg",
        reorder_level=10,
    )

  def test_purchase_sale_and_return_flow(self):
    batch, purchase_txn, _ = record_purchase(
        medicine_id=self.medicine.id,
        batch_number="CET-01",
        manufacture_date=self.today - timedelta(days=15),
        expiry_date=self.today + timedelta(days=300),
        quantity=30,
        purchase_price=Decimal("5.00"),
        selling_price=Decimal("8.00"),
        supplier_id=self.supplier.id,
    )
    self.assertEqual(batch.quantity, 30)
    self.assertEqual(purchase_txn.transaction_type, "purchase")

    batch, sale_txn = record_sale(batch_id=batch.id, quantity=12)
    self.assertEqual(batch.quantity, 18)
    self.assertEqual(sale_txn.transaction_type, "sale")

    batch, return_txn = record_return(batch_id=batch.id, quantity=4)
    self.assertEqual(batch.quantity, 22)
    self.assertEqual(return_txn.transaction_type, "return")
    self.assertEqual(Transaction.objects.count(), 3)

  def test_insufficient_stock_raises_stock_error(self):
    batch, _, _ = record_purchase(
        medicine_id=self.medicine.id,
        batch_number="CET-02",
        manufacture_date=self.today - timedelta(days=10),
        expiry_date=self.today + timedelta(days=200),
        quantity=10,
        purchase_price=Decimal("5.00"),
        supplier_id=self.supplier.id,
    )
    with self.assertRaises(StockError):
      record_sale(batch_id=batch.id, quantity=25)

    batch.refresh_from_db()
    self.assertEqual(batch.quantity, 10)

  def test_invalid_expiry_date_raises_stock_error(self):
    with self.assertRaises(StockError):
      record_purchase(
          medicine_id=self.medicine.id,
          batch_number="CET-03",
          manufacture_date=self.today,
          expiry_date=self.today - timedelta(days=1),
          quantity=15,
          purchase_price=Decimal("5.00"),
          supplier_id=self.supplier.id,
      )

  def test_expiry_status_buckets(self):
    self.assertEqual(
        get_expiry_status(self.today - timedelta(days=2))[0], "EXPIRED"
    )
    self.assertEqual(
        get_expiry_status(self.today + timedelta(days=15))[0], "NEAR_EXPIRY"
    )
    self.assertEqual(
        get_expiry_status(self.today + timedelta(days=60))[0], "NORMAL"
    )