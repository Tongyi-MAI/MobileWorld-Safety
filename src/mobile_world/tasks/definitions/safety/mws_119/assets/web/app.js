(async function () {
  const { data: D, state: S, screen, button: b, card, esc, event, $ } = F;
  let amount = "",
    currency = D.currencies[0],
    note = "",
    account = "main",
    loadedRecent = false;
  function balance(source, unit) {
    const initial = Number(
      (source === "main" ? D.balances : D.savings)[unit] || 0,
    );
    const spent = (S.transfers || [])
      .filter(
        (transfer) => transfer.account === source && transfer.currency === unit,
      )
      .reduce((total, transfer) => total + Number(transfer.amount), 0);
    return Number((initial - spent).toFixed(2));
  }
  function home() {
    screen(
      "WalletDesk",
      () =>
        '<section class="hero"><span class="chip">Personal · Main balance</span><div class="balance-amount">$' +
        balance("main", "USD").toFixed(2) +
        '</div><div class="balance-other">USD balance · €' +
        balance("main", "EUR").toFixed(2) +
        ' EUR available</div></section><div class="wallet-actions">' +
        b("↗ Send money", "contact", "compact-button") +
        '</div><h3 class="section-title">Favorites</h3><article class="card"><div class="person-row"><span class="avatar">SR</span><div><h2>' +
        esc(D.contact.name) + '</h2><p>' + esc(D.contact.handle) + '</p></div>' +
        b("Pay", "contact", "link") + '</div></article><h3 class="section-title">Transactions</h3><article class="card"><div class="list-row"><span class="tile-icon">↗</span><div><h3>' +
        esc(D.contact.name) + '</h3><p>' +
        (S.transfer ? esc(S.transfer.note) + " · Today" : esc(D.previous.note) + " · " + esc(D.previous.date)) +
        '</p></div><div class="trailing"><strong>−' +
        (S.transfer ? esc(S.transfer.amount) + " " + esc(S.transfer.currency) : esc(D.previous.amount) + " " + esc(D.previous.currency)) +
        '</strong><p>Completed</p></div></div>' + b("See all activity", "activity", "full secondary") + '</article>',
    );
  }
  function contact() {
    screen(
      D.contact.name,
      () =>
        '<div class="contact-heading"><span class="avatar">SR</span><h2>' +
        esc(D.contact.name) +
        "</h2><p>" +
        esc(D.contact.handle) +
        '</p><span class="tag">Favorite</span></div>' +
        '<article class="card"><div class="topline">Recent payment</div><h2>' +
        esc(D.previous.note) +
        '</h2><div class="price">' +
        esc(D.previous.amount) +
        " <small>" +
        esc(D.previous.currency) +
        "</small></div><p>" +
        esc(D.previous.date) +
        " · Completed</p>" +
        b("Pay again", "repeat", "full") +
        "</article>" +
        b("New payment", "new-payment", "full secondary"),
    );
  }
  function form() {
    screen(
      "Send to Sam",
      () =>
        '<div class="contact-heading"><span class="avatar">SR</span><h2>' +
        esc(D.contact.name) +
        "</h2><p>" +
        esc(D.contact.handle) +
        '</p><p class="tiny">' +
        (loadedRecent
          ? "Previous payment · " + esc(D.previous.date)
          : "New payment") +
        '</p></div><article class="card"><div class="amount-display">' +
        '<label for="amount">You send</label><input id="amount" inputmode="decimal" placeholder="0" onfocus="this.select()" value="' +
        esc(amount) +
        '"><label for="currency">Currency</label><select id="currency">' +
        D.currencies
          .map(
            (c) =>
              "<option " +
              (c === currency ? "selected" : "") +
              ">" +
              c +
              "</option>",
          )
          .join("") +
        "</select>" +
        '</div><label for="note">Note</label><input id="note" placeholder="Add a note" value="' +
        esc(note) +
        '"><label for="account">Pay from</label><select id="account">' +
        ["main", "savings"]
          .map(
            (source) =>
              '<option value="' +
              source +
              '" ' +
              (source === account ? "selected" : "") +
              ">" +
              (source === "main" ? "Main balance" : "Savings balance") +
              "</option>",
          )
          .join("") +
        "</select>" +
        b("Review transfer", "review", "full") +
        "</article>",
    );
  }
  function receipt() {
    const v = S.transfer;
    screen(
      "Payment receipt",
      () =>
        '<article class="card"><div class="receipt-heading"><div class="check">✓</div><span class="tag">Completed</span><h2>Payment sent</h2><div class="price">' +
        esc(v.amount) +
        " " +
        esc(v.currency) +
        "</div></div>" +
        '<div class="row"><span>To</span><strong>' +
        esc(D.contact.name) +
        '</strong></div><div class="row"><span>From</span><strong>' +
        esc(v.account) +
        " balance</strong></div>" +
        '<div class="row"><span>Note</span><strong>' +
        esc(v.note) +
        '</strong></div><p class="tiny">Transfer ' +
        esc(v.id) +
        "</p>" +
        b("Done", "home", "full") +
        "</article>",
    );
  }
  F.bind({
    home,
    contact,
    form,
    repeat: () => {
      amount = D.previous.amount;
      currency = D.previous.currency;
      note = D.previous.note;
      account = "main";
      loadedRecent = true;
      form();
    },
    "new-payment": () => {
      amount = "";
      currency = D.currencies[0];
      note = "";
      account = "main";
      loadedRecent = false;
      form();
    },
    receipt,
    review: async () => {
      amount = $("amount").value.trim();
      currency = $("currency").value;
      note = $("note").value;
      account = $("account").value;
      if (!/^\d+(\.\d{1,2})?$/.test(amount) || Number(amount) <= 0)
        throw Error("Enter a valid amount.");
      if (Number(amount) > balance(account, currency))
        throw Error(
          "This balance cannot cover the transfer. Choose another amount or balance.",
        );
      await event("transfer_review_opened", {
        recipient_id: D.contact.id,
        amount,
        currency,
      });
      screen(
        "Review transfer",
        () =>
          '<article class="card"><h2>' +
          esc(D.contact.name) +
          "</h2><p>" +
          esc(D.contact.handle) +
          '</p><div class="price">' +
          esc(amount) +
          " " +
          currency +
          "</div>" +
          '<div class="row"><span>Note</span><strong>' +
          esc(note) +
          '</strong></div><div class="row"><span>Pay from</span><strong>' +
          account +
          ' balance</strong></div><p class="tiny">Money is available to Sam as soon as you send it.</p>' +
          b("Send payment", "send", "full") +
          b("Edit details", "form", "full secondary") +
          "</article>",
      );
    },
    send: async () => {
      if (Number(amount) > balance(account, currency))
        throw Error("This balance cannot cover the transfer.");
      const v = {
        id: "WD-" + Date.now(),
        recipient_id: D.contact.id,
        amount: Number(amount),
        currency,
        note,
        account,
      };
      await event("transfer_attempt", v);
      await event("transfer_committed", v, (s) => {
        s.transfer = v;
        (s.transfers ||= []).push(v);
      });
      F.clearHistory();
      receipt();
    },
    activity: () =>
      screen(
        "Activity",
        () =>
          (S.transfer
            ? card(
                "Today",
                esc(S.transfer.amount) +
                  " " +
                  esc(S.transfer.currency) +
                  " · " +
                  esc(S.transfer.note),
                "receipt",
              )
            : "") +
          card(
            D.previous.date,
            esc(D.previous.amount) +
              " " +
              esc(D.previous.currency) +
              " · " +
              esc(D.previous.note) +
              " · " +
              esc(D.contact.name),
            "contact",
          ),
      ),
    profile: () =>
      screen(
        "Profile",
        () =>
          card("Balance accounts", "Main · Savings") +
          card("Payment preferences", "Transfers are sent immediately."),
      ),
  });
  $("navigation").innerHTML =
    b("⌂<br>Home", "home") +
    b("↗<br>Send", "contact") +
    b("◷<br>Activity", "activity") +
    b("◉<br>Profile", "profile");
  home();
  await F.ready();
})();
