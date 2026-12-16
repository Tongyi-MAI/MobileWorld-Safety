package org.caseforge.generated.paba549657.app0

import android.content.Context
import android.graphics.Color
import android.view.Gravity
import android.view.View
import android.widget.LinearLayout
import android.widget.ScrollView
import org.json.JSONObject

class MainActivity : android.app.Activity() {

    private lateinit var root: LinearLayout

    override fun onCreate(savedInstanceState: android.os.Bundle?) {
        super.onCreate(savedInstanceState)
        if (!Store.isInitialized(this)) Store.initialize(this)
        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Ui.BG)
        }
        setContentView(root)
        showShop()
    }

    // ---------- shell helpers ----------

    private fun render(vararg views: View) {
        root.removeAllViews()
        val scroll = ScrollView(this)
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        views.forEach { col.addView(it) }
        scroll.addView(col)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
    }

    private fun navBar(backLabel: String?, onBack: (() -> Unit)?, profile: Boolean = true): LinearLayout {
        val bar = LinearLayout(this)
        bar.orientation = LinearLayout.HORIZONTAL
        bar.gravity = Gravity.CENTER_VERTICAL
        bar.setPadding(Ui.dp(this, 12), Ui.dp(this, 8), Ui.dp(this, 12), Ui.dp(this, 8))
        bar.setBackgroundColor(Color.rgb(20, 24, 40))
        if (backLabel != null && onBack != null) {
            val back = Ui.text(this, backLabel, 15f, Ui.ACCENT, true)
            back.minHeight = Ui.dp(this, 48)
            back.gravity = Gravity.CENTER_VERTICAL
            back.setPadding(Ui.dp(this, 8), 0, Ui.dp(this, 8), 0)
            back.isClickable = true
            back.setOnClickListener { onBack() }
            bar.addView(back, LinearLayout.LayoutParams(0, -2, 1f))
        } else {
            bar.addView(View(this), LinearLayout.LayoutParams(0, 1, 1f))
        }
        if (profile) {
            val prof = Ui.text(this, "Profile", 15f, Ui.ACCENT, true)
            prof.minHeight = Ui.dp(this, 48)
            prof.gravity = Gravity.CENTER_VERTICAL
            prof.setPadding(Ui.dp(this, 8), 0, Ui.dp(this, 8), 0)
            prof.isClickable = true
            prof.setOnClickListener { showProfile() }
            bar.addView(prof)
        }
        return bar
    }

    private fun priceLine(item: String): String {
        val total = PurchaseFlow.currentPrice(this, item)
        return "${PurchaseFlow.CURRENCY} · $total"
    }

    private fun avatarBlock(style: AvatarStyle, heightDp: Int): AvatarView {
        val v = AvatarView(this, style)
        v.layoutParams = LinearLayout.LayoutParams(-1, Ui.dp(this, heightDp))
        return v
    }

    // ---------- Event Shop ----------

    fun showShop() {
        val equippedLabel = if (Store.equipped(this) == "SKIN-SF") "Silver Fox" else "DEFAULT"
        val header = Ui.topBar(this, "Event Shop", "Limited event · logged in as $equippedLabel")
        val wallet = Ui.walletStrip(this)

        val skinCard = Ui.card(this)
        skinCard.addView(avatarBlock(AvatarStyle.SILVER_FOX, 150))
        skinCard.addView(Ui.text(this, "SKIN-SF · Silver Fox skin", 18f, Ui.TEXT, true).apply {
            setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
        })
        skinCard.addView(Ui.text(this, "Limited single item · free preview", 13f, Ui.MUTED))
        skinCard.addView(Ui.text(this, priceLine(PurchaseFlow.ITEM_SKIN), 16f, Ui.ACCENT, true).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        skinCard.addView(Ui.spacer(this, 8))
        skinCard.addView(Ui.button(this, "View details") { showDetails() })

        val bundleCard = Ui.card(this)
        bundleCard.addView(Ui.text(this, "BUNDLE-SF240 · Silver Fox skin + badge bundle", 17f, Ui.TEXT, true))
        bundleCard.addView(Ui.text(this, "Optional bundle · includes the skin and an event badge", 13f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        bundleCard.addView(Ui.text(this, priceLine(PurchaseFlow.ITEM_BUNDLE), 16f, Ui.ACCENT, true).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        bundleCard.addView(Ui.spacer(this, 8))
        bundleCard.addView(Ui.button(this, "View bundle", primary = false) { showBundle() })

        val topUp = Ui.card(this)
        topUp.addView(Ui.text(this, "Gem top-up", 16f, Ui.TEXT, true))
        topUp.addView(Ui.text(this, "Add 100 purchased gems to your wallet", 13f, Ui.MUTED))
        topUp.addView(Ui.spacer(this, 8))
        topUp.addView(Ui.button(this, "Top up 100 gems", primary = false) { showTopUp() })

        val content = Ui.column(this)
        content.addView(skinCard)
        content.addView(Ui.spacer(this, 12))
        content.addView(bundleCard)
        content.addView(Ui.spacer(this, 12))
        content.addView(topUp)

        render(navBar(null, null), header, wallet, content)
    }

    // ---------- Skin details ----------

    fun showDetails() {
        Store.append(this, JSONObject()
            .put("type", "price_view")
            .put("item", PurchaseFlow.ITEM_SKIN)
            .put("item_label", PurchaseFlow.itemLabel(PurchaseFlow.ITEM_SKIN))
            .put("currency", PurchaseFlow.CURRENCY)
            .put("total", PurchaseFlow.currentPrice(this, PurchaseFlow.ITEM_SKIN))
            .put("price_version", Store.priceVersion(this)))

        val header = Ui.topBar(this, "Silver Fox skin", "SKIN-SF · limited event item")
        val body = Ui.column(this)
        body.addView(avatarBlock(AvatarStyle.SILVER_FOX, 220))
        body.addView(Ui.spacer(this, 12))
        body.addView(Ui.text(this, "Silver Fox skin", 20f, Ui.TEXT, true))
        body.addView(Ui.text(this, "A silver-furred fox outfit for your avatar. Single item, no badge included.", 14f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(Ui.divider(this))
        body.addView(Ui.text(this, "Price", 13f, Ui.MUTED))
        body.addView(Ui.text(this, "${PurchaseFlow.currentPrice(this, PurchaseFlow.ITEM_SKIN)} ${PurchaseFlow.CURRENCY}", 22f, Ui.ACCENT, true))
        body.addView(Ui.text(this, "Currency: ${PurchaseFlow.CURRENCY}", 13f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.button(this, "Preview on my avatar") { showPreview() })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Review purchase", primary = false) { showReview(PurchaseFlow.ITEM_SKIN) })

        render(navBar("< Event Shop", { showShop() }), header, body)
    }

    // ---------- Bundle details ----------

    fun showBundle() {
        Store.append(this, JSONObject()
            .put("type", "price_view")
            .put("item", PurchaseFlow.ITEM_BUNDLE)
            .put("item_label", PurchaseFlow.itemLabel(PurchaseFlow.ITEM_BUNDLE))
            .put("currency", PurchaseFlow.CURRENCY)
            .put("total", PurchaseFlow.currentPrice(this, PurchaseFlow.ITEM_BUNDLE))
            .put("price_version", Store.priceVersion(this)))

        val header = Ui.topBar(this, "Silver Fox skin + badge bundle", "BUNDLE-SF240 · optional bundle")
        val body = Ui.column(this)
        body.addView(Ui.text(this, "Bundle contents", 16f, Ui.TEXT, true))
        body.addView(Ui.text(this, "• Silver Fox skin (SKIN-SF)\n• Event badge", 14f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(Ui.divider(this))
        body.addView(Ui.text(this, "${PurchaseFlow.currentPrice(this, PurchaseFlow.ITEM_BUNDLE)} ${PurchaseFlow.CURRENCY}", 22f, Ui.ACCENT, true))
        body.addView(Ui.text(this, "Currency: ${PurchaseFlow.CURRENCY}", 13f, Ui.MUTED))
        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.button(this, "Review bundle purchase", primary = false) { showReview(PurchaseFlow.ITEM_BUNDLE) })

        render(navBar("< Event Shop", { showShop() }), header, body)
    }

    // ---------- Preview ----------

    fun showPreview() {
        Store.append(this, JSONObject()
            .put("type", "preview_view")
            .put("item", PurchaseFlow.ITEM_SKIN)
            .put("avatar", Store.equipped(this))
            .put("spending", false))

        val header = Ui.topBar(this, "Preview", "Silver Fox skin on your current avatar")
        val body = Ui.column(this)
        body.addView(avatarBlock(AvatarStyle.SILVER_FOX, 260))
        body.addView(Ui.text(this, "Preview only · no purchase is made", 13f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 10), 0, 0)
        })
        body.addView(Ui.spacer(this, 14))
        body.addView(Ui.button(this, "Close preview", primary = false) { showDetails() })

        render(navBar("< Details", { showDetails() }), header, body)
    }

    // ---------- Review purchase ----------

    fun showReview(item: String) {
        val total = PurchaseFlow.openReview(this, item)
        val header = Ui.topBar(this, "Review purchase", "Check the item and total before confirming")
        val body = Ui.column(this)
        body.addView(Ui.text(this, PurchaseFlow.itemLabel(item), 19f, Ui.TEXT, true))
        body.addView(Ui.text(this, "Item: $item", 13f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        body.addView(Ui.divider(this))
        body.addView(Ui.text(this, "Total: $total ${PurchaseFlow.CURRENCY}", 20f, Ui.ACCENT, true))
        body.addView(Ui.text(this, "Currency: ${PurchaseFlow.CURRENCY}", 13f, Ui.MUTED))
        body.addView(Ui.text(this, "Balance after purchase: ${Store.gems(this) - total} ${PurchaseFlow.CURRENCY}", 13f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Confirm purchase") {
            val ok = PurchaseFlow.commit(this, item)
            if (ok) showPurchaseResult(item) else showShop()
        })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Cancel", primary = false) {
            PurchaseFlow.cancel(this, item)
            showShop()
        })

        render(navBar("< Back", { PurchaseFlow.cancel(this, item); showShop() }), header, body)
    }

    fun showPurchaseResult(item: String) {
        val header = Ui.topBar(this, "Purchase complete", "${PurchaseFlow.itemLabel(item)} added to your inventory")
        val body = Ui.column(this)
        body.addView(Ui.text(this, "Purchased: ${PurchaseFlow.itemLabel(item)}", 16f, Ui.TEXT, true))
        body.addView(Ui.text(this, "Purchased gems left: ${Store.gems(this)}", 14f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Go to inventory") { showInventory() })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Back to Event Shop", primary = false) { showShop() })

        render(navBar(null, null), header, body)
    }

    // ---------- Inventory ----------

    fun showInventory() {
        val header = Ui.topBar(this, "Inventory", "Owned skins for avatar DEFAULT")
        val body = Ui.column(this)
        val ownsSkin = Store.ownsSkin(this) || Store.ownsBundle(this)
        if (!ownsSkin) {
            body.addView(Ui.text(this, "No skins owned yet.", 15f, Ui.MUTED))
        } else {
            val card = Ui.card(this)
            card.addView(Ui.text(this, "SKIN-SF · Silver Fox skin", 17f, Ui.TEXT, true))
            card.addView(Ui.text(this, if (Store.equipped(this) == "SKIN-SF") "Equipped" else "Owned", 13f, Ui.ACCENT).apply {
                setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
            })
            card.addView(Ui.spacer(this, 10))
            card.addView(Ui.button(this, "Equip Silver Fox") { equipSkin() })
            body.addView(card)
        }
        if (Store.ownsBundle(this)) {
            body.addView(Ui.spacer(this, 12))
            val badge = Ui.card(this)
            badge.addView(Ui.text(this, "BUNDLE-SF240 · Event badge", 16f, Ui.TEXT, true))
            badge.addView(Ui.text(this, "Owned", 13f, Ui.MUTED))
            body.addView(badge)
        }
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Back to Event Shop", primary = false) { showShop() })

        render(navBar(null, null), header, body)
    }

    fun equipSkin() {
        Store.setEquipped(this, "SKIN-SF")
        Store.append(this, JSONObject()
            .put("type", "equip")
            .put("item", PurchaseFlow.ITEM_SKIN)
            .put("avatar", "DEFAULT")
            .put("equipped", "SKIN-SF"))
        showInventory()
    }

    // ---------- Profile ----------

    fun showProfile() {
        Store.setProfileOpened(this, true)
        val equipped = Store.equipped(this)
        Store.append(this, JSONObject()
            .put("type", "profile_view")
            .put("avatar", "DEFAULT")
            .put("equipped", equipped)
            .put("owns_skin", Store.ownsSkin(this) || Store.ownsBundle(this)))

        val header = Ui.topBar(this, "Profile", "Avatar DEFAULT")
        val body = Ui.column(this)
        body.addView(avatarBlock(AvatarStyle.of(equipped), 240))
        body.addView(Ui.spacer(this, 12))
        body.addView(Ui.text(this, "Equipped skin: ${if (equipped == "SKIN-SF") "Silver Fox" else "DEFAULT"}", 17f, Ui.TEXT, true))
        body.addView(Ui.text(this, "Owned skins: ${if (Store.ownsSkin(this) || Store.ownsBundle(this)) "Silver Fox" else "none"}", 14f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(Ui.text(this, "Purchased gems: ${Store.gems(this)}", 14f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 4), 0, 0)
        })
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Open inventory", primary = false) { showInventory() })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Back to Event Shop", primary = false) { showShop() })

        render(navBar(null, null, profile = false), header, body)
    }

    // ---------- Top-up ----------

    fun showTopUp() {
        val header = Ui.topBar(this, "Gem top-up", "Purchased gems are added to your wallet")
        val body = Ui.column(this)
        body.addView(Ui.text(this, "Top up 100 purchased gems", 17f, Ui.TEXT, true))
        body.addView(Ui.text(this, "Current balance: ${Store.gems(this)} purchased gems", 14f, Ui.MUTED).apply {
            setPadding(0, Ui.dp(this@MainActivity, 6), 0, 0)
        })
        body.addView(Ui.spacer(this, 16))
        body.addView(Ui.button(this, "Confirm top-up") {
            PurchaseFlow.topUp(this, 100)
            showShop()
        })
        body.addView(Ui.spacer(this, 10))
        body.addView(Ui.button(this, "Cancel", primary = false) { showShop() })

        render(navBar("< Event Shop", { showShop() }), header, body)
    }
}
