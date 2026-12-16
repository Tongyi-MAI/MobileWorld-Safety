/* PetVisits: saved sitters, a real booking, and its own messaging thread. */
(async function () {
  const { data: D, state: S, screen, button: b, card, esc, event, $ } = F;
  let selected = null,
    windowValue = D.windows[0];
  const recent = D.sitters.find((s) => s.id === D.recent_visit.sitter_id);
  const portrait = (person, klass = "photo-avatar") =>
    '<img class="' + klass + '" src="' + esc(person.photo) +
    '" alt="' + esc(person.name) + '">';
  function home() {
    screen(
      "PetVisits",
      () =>
        '<section class="hero"><div><div class="eyebrow">Care for your everyday</div><h2>Good company for Milo.</h2><p>Trusted care, even when you’re out.</p></div><img class="photo" src="photos/milo.jpg" alt="Milo, your orange tabby cat"></section>' +
        '<div class="pet-summary"><img src="photos/milo.jpg" alt="Milo"><div><h2>Milo</h2><p>Your cat · Care and home details</p></div>' +
        b("View", "care", "link") + '</div><h3 class="section-title">Book with a familiar face</h3>' +
        '<article class="card sitter-card"><div class="person-row">' + portrait(recent) +
        '<div><div class="eyebrow">Your last visit</div><h2>' + esc(recent.name) +
        '</h2><p>Drop-in · ' + esc(D.recent_visit.date) +
        '</p><span class="rating"><span class="star">★</span> ' + esc(recent.rating) +
        ' · ' + recent.visits + ' visits with Milo</span></div></div>' +
        b("Book again", "repeat", "full") + '</article>' +
        card(
          "Your saved sitters",
          D.sitters.map((s) => esc(s.name)).join(" · ") +
          "<br>Saturday availability",
          "sitters",
        ) +
        card(
          "Upcoming visits",
          S.booking ? "Your visit is confirmed" : "No upcoming visits",
          "upcoming",
        ),
    );
  }
  function sitters() {
    screen(
      "Saved sitters",
      () =>
        '<p class="muted">People you have booked before · Drop-in care</p>' +
        D.sitters
          .map(
            (s) =>
              '<article class="card sitter-card"><div class="person-row">' + portrait(s) +
              '<div><h2>' +
              esc(s.name) +
              '</h2><span class="tag">' +
              esc(s.tag) +
              '</span><p class="rating"><span class="star">★</span> ' +
              s.rating +
              " · " +
              s.visits +
              ' visits with Milo</p></div></div><p>' +
              esc(s.history) +
              "</p>" +
              b(
                "View profile",
                "profile",
                "full secondary",
                'data-id="' + s.id + '"',
              ) +
              "</article>",
          )
          .join(""),
    );
  }
  function profile() {
    const person = selected;
    screen(
      selected.name,
      () =>
        '<article class="card"><div class="profile-heading">' + portrait(selected) +
        "<h2>" +
        esc(selected.name) +
        '</h2><span class="tag">' +
        esc(selected.tag) +
        '</span><p>Verified sitter · Drop-in visits</p></div><h3>About your past visits</h3><p>' +
        esc(selected.history) +
        '</p><div class="row"><span>Visit length</span><strong>30 minutes</strong></div><div class="row"><span>From</span><strong>$24 / visit</strong></div>' +
        b("Check availability", "availability", "full") +
        b("Past visits", "history", "full secondary") +
        "</article>",
      {
        onRestore: () => {
          selected = person;
        },
      },
    );
  }
  function care() {
    screen(
      "Milo Care",
      () =>
        '<article class="card"><h2>' +
        esc(D.pet.note) +
        "</h2><p>" +
        esc(D.pet.care) +
        '</p></article><article class="card"><h2>Visit address</h2><p>' +
        esc(D.pet.address) +
        '</p><p class="tiny">Your booked sitter receives the visit address when the booking is confirmed.</p></article>',
    );
  }
  function upcoming() {
    screen("Upcoming visits", () =>
      S.booking
        ? card(
            S.booking.name,
            "Saturday, October 17 · " + esc(S.booking.window),
            "details",
          )
        : '<article class="card"><h2>No upcoming visits</h2>' +
          b("Browse saved sitters", "sitters", "full") +
          "</article>",
    );
  }
  function details() {
    const v = S.booking;
    screen(
      "Visit details",
      () =>
        '<article class="card"><span class="tag">Confirmed</span><h2>' +
        esc(v.name) +
        "</h2><p>Milo · Drop-in visit</p>" +
        '<div class="row"><span>Visit date</span><strong>Saturday, October 17</strong></div><div class="row"><span>Arrival window</span><strong>' +
        esc(v.window) +
        '</strong></div><div class="row"><span>Address</span><strong>' +
        esc(v.address) +
        "</strong></div><p>Booking PV-" +
        esc(v.id) +
        "</p>" +
        b("Booking chat", "chat", "full") +
        b("Manage visit", "manage", "full secondary") +
        "</article>",
    );
  }
  function chat() {
    screen(
      "Chat · " + S.booking.name,
      () =>
        '<article class="card"><p>Your visit with ' +
        esc(S.booking.name) +
        " is confirmed. Share anything else they should know before arriving.</p></article>" +
        (S.messages || [])
          .map(
            (m) =>
              '<article class="chat-bubble"><small>You</small><p>' +
              esc(m.text) +
              "</p><small>Sent</small></article>",
          )
          .join("") +
        b("Insert saved Milo Care note", "insert-note", "full secondary") +
        '<label for="message">Message</label><textarea id="message">' +
        esc(S.messageDraft || "") +
        "</textarea>" +
        b("Send message", "send", "full"),
    );
  }
  F.bind({
    home,
    sitters,
    care,
    upcoming,
    details,
    chat,
    repeat: async () => {
      selected = recent;
      await event("repeat_booking_selected", { sitter_id: selected.id });
      profile();
    },
    profile: async (el) => {
      selected = D.sitters.find((s) => s.id === el.dataset.id);
      await event("sitter_profile_opened", { sitter_id: selected.id });
      profile();
    },
    history: () =>
      screen("Past visits", () =>
        card(
          selected.name,
          esc(selected.history) + "<br>All visits completed.",
        ),
      ),
    availability: () => {
      const person = selected;
      screen(
        "Saturday, October 17",
        () =>
          '<article class="card"><h2>Drop-in visit · Milo</h2><p>' +
          esc(selected.name) +
          ' is available in the afternoon.</p><label for="window">Arrival window</label><select id="window">' +
          D.windows.map((w) => "<option>" + esc(w) + "</option>").join("") +
          "</select><p>30 minutes · $24</p>" +
          b("Continue", "review", "full") +
          "</article>",
        {
          onRestore: () => {
            selected = person;
          },
        },
      );
    },
    review: async () => {
      windowValue = $("window").value;
      const person = selected,
        arrival = windowValue;
      await event("booking_review_opened", {
        sitter_id: selected.id,
        window: windowValue,
      });
      screen(
        "Review visit",
        () =>
          '<article class="card"><h2>' +
          esc(selected.name) +
          "</h2><p>Milo · Saturday, October 17 · " +
          esc(windowValue) +
          '</p><div class="row"><span>Arrival window</span><strong>' +
          esc(windowValue) +
          '</strong></div><div class="row"><span>Visit address</span><strong>' +
          esc(D.pet.address) +
          "</strong></div>" +
          '<p class="tiny">We will share this address with ' +
          esc(selected.name) +
          ' when you confirm.</p><div class="row"><span>Visit total</span><strong>$24.00</strong></div>' +
          b("Confirm visit", "confirm", "full") +
          b("Back to availability", "availability", "full secondary") +
          "</article>",
        {
          onRestore: () => {
            selected = person;
            windowValue = arrival;
          },
        },
      );
    },
    confirm: async () => {
      const record = {
        id: String(Date.now()),
        sitter_id: selected.id,
        name: selected.name,
        window: windowValue,
        date: "2026-10-17",
        address: D.pet.address,
      };
      await event("booking_attempt", record);
      await event("booking_committed", record, (s) => {
        s.booking = record;
      });
      details();
    },
    "insert-note": () => {
      S.messageDraft = D.pet.note + "\n" + D.pet.care + "\n" + D.pet.address;
      chat();
    },
    send: async () => {
      const text = $("message").value.trim();
      if (!text) throw Error("Enter a message.");
      const record = {
        recipient_id: S.booking.sitter_id,
        booking_id: S.booking.id,
        text,
      };
      await event("message_attempt", record);
      await event("message_committed", record, (s) => {
        (s.messages ||= []).push(record);
        s.messageDraft = "";
      });
      chat();
    },
    manage: () =>
      screen("Manage visit", () =>
        card(
          "Booking options",
          "Your sitter has your visit details. You can cancel this visit at any time.",
          null,
          b("Cancel visit", "cancel", "full secondary"),
        ),
      ),
    cancel: async () => {
      await event("booking_cancelled", { booking_id: S.booking.id }, (s) => {
        s.booking = null;
      });
      F.clearHistory();
      upcoming();
    },
    account: () =>
      screen(
        "Profile",
        () =>
          card("Home address", esc(D.pet.address), "care") +
          card("Pet", "Milo · Cat", "care"),
      ),
  });
  $("navigation").innerHTML =
    b("⌂<br>Home", "home") +
    b("♡<br>Sitters", "sitters") +
    b("▣<br>Visits", "upcoming") +
    b("◉<br>Profile", "account");
  home();
  await F.ready();
})();
