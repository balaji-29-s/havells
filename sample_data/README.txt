============================================================
  HAVELLS INSIGHT OS — SAMPLE TEST DATA
============================================================

STEP 1 — Products already created in DB:
-----------------------------------------
  AC    → ID: 686ecfc3-5830-4f18-9506-ec7716aae68b
           Name: Havells Inverter AC 1.5 Ton
           File: ac_reviews.csv  (25 reviews)

  Fan   → ID: 4779e711-f3b9-4dfa-ae8b-d305676b2d52
           Name: Havells Ceiling Fan 1200mm
           File: fan_reviews.csv  (20 reviews)

  Geyser→ ID: 322045a3-fac6-4e1f-a104-611e4be30d79
           Name: Havells Geyser 15L
           File: geyser_reviews.csv  (22 reviews)


STEP 2 — How to upload via UI:
--------------------------------
  1. Open http://localhost:3000
  2. Go to the Reviews / Upload section
  3. Enter the Product ID from above
  4. Upload the corresponding CSV file
  5. Wait ~30-60 seconds for the pipeline to process

  OR upload via API (Swagger UI):
    http://localhost:8000/docs
    → POST /api/v1/reviews/upload/csv
    → Form fields: product_id + file


CSV COLUMNS:
-------------
  text        (required) — review text
  rating      (optional) — 1.0 to 5.0
  date        (optional) — YYYY-MM-DD
  source      (optional) — amazon / flipkart / etc.
  location    (optional) — city name
  reviewer_id (optional) — any string ID

============================================================
