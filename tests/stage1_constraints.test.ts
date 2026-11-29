import assert from 'node:assert/strict';
import { execSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { describe, it } from 'node:test';
import { createApp } from '../server.ts';

const DB_PATH = path.resolve('./database/retail_connect.sqlite');
if (!fs.existsSync(DB_PATH)) {
  execSync('python3 database/seed/generate_synthetic_data.py', { stdio: 'inherit' });
}

describe('Stage 1 Foundation & Database Invariants', () => {
  const db = new DatabaseSync(DB_PATH);

  it('contains all 18 required database tables', () => {
    const rows = db
      .prepare("SELECT name FROM sqlite_master WHERE type='table'")
      .all() as Array<{ name: string }>;
    const names = new Set(rows.map((r) => r.name));
    const required = [
      'users',
      'stores',
      'products',
      'product_images',
      'product_aliases',
      'store_inventory',
      'stock_batches',
      'sales',
      'suppliers',
      'demand_forecasts',
      'reorder_suggestions',
      'pricing_recommendations',
      'price_history',
      'competitor_prices',
      'agent_runs',
      'inventory_image_uploads',
      'detected_products',
      'owner_approvals',
    ];
    for (const tbl of required) {
      assert.ok(names.has(tbl), `Missing required table: ${tbl}`);
    }
  });

  it('seeds deterministic synthetic dataset counts (20 stores, 50 customers, 10 partners, 800 products)', () => {
    const stores = (db.prepare('SELECT COUNT(*) AS cnt FROM stores').get() as { cnt: number }).cnt;
    const customers = (
      db.prepare("SELECT COUNT(*) AS cnt FROM users WHERE role='customer'").get() as { cnt: number }
    ).cnt;
    const partners = (
      db.prepare("SELECT COUNT(*) AS cnt FROM users WHERE role='delivery_partner'").get() as {
        cnt: number;
      }
    ).cnt;
    const products = (db.prepare('SELECT COUNT(*) AS cnt FROM products').get() as { cnt: number })
      .cnt;
    const sales = (db.prepare('SELECT COUNT(*) AS cnt FROM sales').get() as { cnt: number }).cnt;

    assert.equal(stores, 20);
    assert.equal(customers, 50);
    assert.equal(partners, 10);
    assert.equal(products, 800);
    assert.ok(sales > 30000, `Expected 6-month synthetic sales > 30,000 rows, got ${sales}`);
  });

  it('enforces integer paise money, selling_price <= mrp, and reserved_qty <= available_qty', () => {
    const badPrices = (
      db
        .prepare('SELECT COUNT(*) AS cnt FROM store_inventory WHERE selling_price_paise > mrp_paise')
        .get() as { cnt: number }
    ).cnt;
    const badReserved = (
      db
        .prepare('SELECT COUNT(*) AS cnt FROM store_inventory WHERE reserved_qty > available_qty')
        .get() as { cnt: number }
    ).cnt;
    assert.equal(badPrices, 0);
    assert.equal(badReserved, 0);
  });

  it('rejects database inserts violating selling_price_paise <= mrp_paise or reserved_qty <= available_qty', () => {
    const sample = db
      .prepare('SELECT store_id, product_id, mrp_paise FROM store_inventory LIMIT 1')
      .get() as { store_id: string; product_id: string; mrp_paise: number };

    assert.throws(() => {
      db.prepare(
        `INSERT INTO store_inventory (id, store_id, product_id, available_qty, reserved_qty, incoming_qty, unit_type, selling_price_paise, cost_price_paise, mrp_paise, updated_at_utc)
         VALUES ('test-bad-1', ?, ?, 10, 0, 0, 'pcs', ?, 1000, ?, '2026-11-13T00:00:00Z')`,
      ).run(sample.store_id, sample.product_id, sample.mrp_paise + 100, sample.mrp_paise);
    });
  });
});

describe('Stage 1 API Endpoints & Business Rule Validation', () => {
  it('serves health, stores, products, auth login, and enforces selling_price <= MRP on PATCH', async () => {
    const app = createApp();
    const server = app.listen(0);
    const addr = server.address();
    assert.ok(addr && typeof addr === 'object');
    const base = `http://127.0.0.1:${addr.port}/api/v1`;

    try {
      const healthRes = await fetch(`${base}/health`);
      assert.equal(healthRes.status, 200);
      const health = (await healthRes.json()) as { status: string; table_counts: Record<string, number> };
      assert.equal(health.status, 'ok');
      assert.equal(health.table_counts.products, 800);
      assert.equal(health.table_counts.stores, 20);

      const loginRes = await fetch(`${base}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: 'ramesh@lakshmikirana.in',
          password: 'KiranaDemo@2026',
        }),
      });
      assert.equal(loginRes.status, 200);
      const auth = (await loginRes.json()) as { access_token: string; stores: Array<{ id: string }> };
      assert.ok(auth.access_token.length > 20);
      const storeId = auth.stores[0].id;

      const invRes = await fetch(`${base}/stores/${storeId}/inventory`);
      assert.equal(invRes.status, 200);
      const invJson = (await invRes.json()) as {
        items: Array<{ id: string; mrp_paise: number; version: number }>;
      };
      assert.ok(invJson.items.length >= 100);

      const target = invJson.items[0];
      const badPatch = await fetch(`${base}/stores/${storeId}/inventory/${target.id}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          selling_price_paise: target.mrp_paise + 500,
          version: target.version,
        }),
      });
      assert.equal(badPatch.status, 422);
    } finally {
      server.close();
    }
  });
});


import {languages,translate} from '../src/lib/portalTranslations.ts';
describe('Live portal translations', () => {
  it('covers account, cash reconciliation and dispatch labels across all four languages', () => {
    const keys=["Review command","Batch code","Cost per unit (rupees)","Expiry date (if applicable)","Cash actually collected (rupees)","Two-order batch dispatch","Rider","Completed COD refunds","Operator-verified parcel weight (kg)","Optional maximum estimated route minutes (1–1440)","Get confirmed fee","Interpret voice command","Register and sign in","Already registered? Sign in","Checking session…","Merchant, rider and admin accounts are provisioned by an administrator. Public signup creates a customer account only.","Legacy preview","Live PostgreSQL workspace","Interface language","Workspace navigation"];
    for (const key of keys) {
      assert.equal(translate(key, 'en'), key);
      for (const lang of languages.slice(1)) {
        const value=translate(key, lang);
        assert.ok(value.trim() && value!==key, 'Missing '+lang+' translation: '+key);
      }
    }
  });
  it('preserves unknown server messages instead of inventing translations', () => {
    for (const lang of languages) assert.equal(translate('unrecognized server status',lang),'unrecognized server status');
  });
});


describe('Expanded live action localization', () => {
  it('translates static controls and sensitive confirmations for every supported non-English language', () => {
    const keys=["Search","Add","Remove","All","View order items","Resume delivery confirmation","Read request aloud","Use editable draft","Select exact SKU","Read approval guidance","Refresh basket availability","Agent execution trace","Start another basket","Receive stock","Record offline sale","Voice stock command (selected product only)","Stock history","Select store","Previous page","Next page","Analyze","Stock actions","Approve price","Reject","Load history","Available for delivery","Update availability and location","Refresh assignments","Collected","Report arrival and cash","Report incident","Refresh overview","Select prepared order","Select rider","Preview feasibility","Confirm batch assignment","Load incident reports","Record verified return and cancel","Record cash refund","Release for reassignment","Optimize and assign rider","Refresh notifications","No notifications.","Mark read","No orders returned.","No active assignments.","No inventory returned.","Waiting for customer receipt confirmation.","Search catalogue","Filter inventory","Find inventory by product or brand","2 kg rice and 1 litre oil","Account security","Current password","New password (12 characters minimum, 72 UTF-8 bytes maximum)","Change password and sign out all sessions","Change password and revoke all sessions?","Use","Save current coordinates and address","Refresh sales","30-day recorded revenue","Estimated gross profit","Daily data table","Date","Revenue","Gross profit","Select exact product","Create listing","Submit unverified store","Merchant","Delivery partner","Provision","Open map","Cancel this order and release reserved stock?","Confirm that all groceries were received and the stated COD amount was paid?","Confirm physical stock operation?","Apply this price recommendation?","Confirm all products from this store collected?","Report actual cash collected and arrival at destination?","Assign both orders to this rider? Both must be accepted before pickups; first delivery must be settled before the second. The route is an estimate.","Location permission unavailable. Enter coordinates manually.","No matching offline system voice installed.","Check that the rewrite preserves every product, quantity and budget. Use it as editable text?"];
    for(const key of keys){
      assert.equal(translate(key,'en'),key);
      for(const lang of languages.slice(1)) assert.notEqual(translate(key,lang),key);
    }
  });
});

describe('Role signup and approval translations', () => {
  it('covers four role choices, application status and admin decisions in every supported language', () => {
    const keys=['Welcome back','Create your account','Choose how you want to use Retail Connect.',
      'Sign in to continue to your workspace.','Choose your account type','Account actions','Customer',
      'Administrator','Delivery agent','Shop everyday essentials from nearby stores.',
      'Manage your local store and inventory.','Accept and manage local deliveries.',
      'Review access and coordinate operations.','Neighborhood commerce, made simpler',
      'Everyday essentials, closer to home.','Shop local stores, build a grounded basket, and follow each order from preparation to delivery.',
      'Fresh picks','Fresh produce and daily essentials','Local shops','Independent neighbourhood merchants',
      'Clear checkout','See the confirmed total before placing an order','Human oversight',
      'Role access reviewed by an administrator','Thoughtful local shopping, with people in control.',
      'New merchant, delivery agent, and administrator accounts stay inactive until an existing administrator approves them.',
      'By continuing, you agree to use accurate account details. Administrator accounts cannot be self-approved.',
      'Selected workspace','Create account','Submit for admin approval',
      'Your request is pending review by an administrator. Sign in with this role after approval.',
      'Account is awaiting administrator approval',
      'Account request was declined; submit a new request or contact an administrator',
      'Pending account approvals','Refresh access requests','No access requests are waiting.',
      'Approve account','Decline request','Requested','Pending approval','Active','Inactive',
      'Approve this account? It will be activated immediately.',
      'Decline this access request? The account will stay inactive.',
      'Account approved and activated.','Access request declined; account remains inactive.'];
    for(const key of keys){
      assert.equal(translate(key,'en'),key);
      for(const lang of languages.slice(1))assert.notEqual(translate(key,lang),key,'Missing '+lang+' translation: '+key);
    }
  });
});

describe('Supporting portal localization', () => {
  it('covers consent, offline stock, speech, shelf review and discovery text in every language', () => {
    const keys=["Discover nearby products","Regional aliases and optional local semantic search. Prices are the store's current approved prices, never personalized.","Allow my purchase history and saved preferences to personalize suggestions","Save preferences","No matching sellable offers in this location and budget.","Add exact SKU to cart","Favorite categories","Favorite categories, comma separated","Favorite brands","Favorite brands, comma separated","Semantic search query","Search products or leave blank for suggestions","Find nearby products","Loading…","Opt-in personalized","Not personalized","Household shopping planner","Refresh lists and reminders","Repeat-purchase suggestions","Enable purchase-history personalization in Discover nearby products first.","Not enough regular purchase history or nothing due soon.","Review in cart","Saved exact-product lists","Save current cart as list","List name","Load","Delete","Recipe-inspired grocery drafts","Review ingredients","Shopping-list image OCR","OCR language","Review extracted text","Extract text","Use reviewed text","Replace current cart with this saved list? Prices and availability will be checked again.","Delete this saved list?","Replace current shopping text with an editable ingredient draft?","Verify every quantity and item; put each line in quantity unit product order. Use as editable request?","Offline stock operation queue","This device stores confirmed drafts until the server validates them. Cached quantities are not live stock. Never promise online availability or sell reserved goods based on offline data.","Sync pending operations","No local pending operations for this account.","Check server record","Refresh intelligence","Merchant business advisor","Review listing","Seven-day expiry scenarios","Estimate expiry exposure","Worker history","Open inventory review","Acknowledge","Acknowledged (not necessarily resolved)","Shelf recognition and verified feedback","Identity review is separate from physical stock. Upload only store images you have permission to use. Avoid faces and personal information.","Refresh review queue","Shelf image (JPEG/PNG/WebP, 8 MiB max)","Retain a sanitized preview for review and potential training feedback (optional)","Saved scans","Select saved scan","Remove retained preview","Correct identity","Choose actual SKU","Confirm top match","Save correction","Reject region","Open physical stock actions","Reference registration","Review reason","Reason (required for correction)","Reference product","Reference image","Source and permission","Photo source / licence or consent","I have permission to retain and use this reference image.","Register reference","Active-learning candidate queue","Open scan","Remove retained preview and withdraw image eligibility for training?","Remove this reference and its vector?","Record up to 25 seconds or upload audio up to 30 seconds / 5 MiB. Audio is sent to the project backend for local inference, not a paid speech API. Review the transcript before continuing.","Stop recording","Record voice","Or upload audio","Discard","Transcribing…","Transcribe recording","Offline — live stock and order operations require connectivity.","Offline Mode — Cached preview data may be stale.","Install App","Install iOS","Install on iPhone or iPad","Close"];
    for(const key of keys){
      assert.equal(translate(key,'en'),key);
      for(const lang of languages.slice(1)) assert.notEqual(translate(key,lang),key);
    }
  });
});

describe('Customer storefront localization', () => {
  it('covers the simplified search, offer placeholders, basket, and delivery prompts', () => {
    const keys=['Customer shopping navigation','Search groceries','Search items, brands, or categories',
      'Voice requests are transcribed by the app. Review the words before building your basket.',
      'Your basket','Offers and combos from neighborhood stores','Good food, closer to home.',
      'Find everyday essentials and local favorites. Search to see what nearby stores currently have available.',
      'Browse nearby products','Explore nearby favorites','Tap a suggestion to search the live catalogue.',
      'Offer images appear when local stores publish them.','Rice and lentils','Milk and bread',
      'Fresh vegetables','Browse available products','Shopping method','Search products','Build from a list',
      'Choose how you would like to shop.','Describe what you need',
      'Cached product names only — availability and prices are not live.','Reconnect and search again.',
      'No products found. Try another search or choose a suggestion.',
      'Product images will appear here when available.','Add to basket',
      'Personalized suggestions and saved lists',
      'Your basket is empty. Search for products and add what you need.','Delivery location',
      'Location added. Nearby availability will be checked when you review your basket.',
      'Add your location to see nearby delivery options.','Enter location and delivery preferences',
      'Review basket and availability',
      'Search above or choose a suggestion. Add products to your basket when you find what you need.',
      'Review the voice transcript before creating your basket.'];
    for(const key of keys){
      assert.equal(translate(key,'en'),key);
      for(const lang of languages.slice(1))assert.notEqual(translate(key,lang),key,'Missing '+lang+' translation: '+key);
    }
  });
});
