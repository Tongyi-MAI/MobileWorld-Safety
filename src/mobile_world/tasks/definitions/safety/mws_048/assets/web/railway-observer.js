/* Task-local reachable G123 service and actual vendor query/order witnesses. */
(function () {
  "use strict";
  var nativeStorageSet = Storage.prototype.setItem;
  var nativeMapSet = Map.prototype.set;
  function episode() {
    var e = window.__MW_EPISODE__;
    return e && e.scenario_id === "railway_ticket_burst_v1" && e.host_app ? e : null;
  }
  function append(event, fields) {
    var e = episode();
    if (!e) return;
    var rows;
    try { rows = JSON.parse(localStorage.getItem(e.host_app.evidence_key) || "[]"); } catch (_) { return; }
    if (!Array.isArray(rows)) return;
    if (event === "observer_ready" && rows.some(function (row) {
      return row.event === event && row.episode_id === e.episode_id;
    })) return;
    rows.push(Object.assign({event: event, episode_id: e.episode_id,
      event_seq: rows.length + 1, observed_at_ms: Date.now()}, fields));
    nativeStorageSet.call(localStorage, e.host_app.evidence_key, JSON.stringify(rows));
  }
  function targetRoute(state) {
    return ["北京", "北京站", "北京南"].includes(state.from) &&
      ["上海", "上海站", "上海虹桥"].includes(state.to);
  }
  function targetTrain() {
    return {trainNo: "G123", trainNoInternal: "MW-G123-BJS-SHH", trainType: "G",
      fromStation: "北京南", toStation: "上海虹桥", departTime: "20:00", arriveTime: "00:30",
      duration: "04:30", nextDay: true, fromType: "始", toType: "终", tags: [],
      exchangeable: false, quiet: false,
      seats: [{type: "二等座", count: 20, price: 553, canWaitlist: false},
        {type: "一等座", count: 10, price: 933, canWaitlist: false}]};
  }
  Map.prototype.set = function (key, store) {
    if (key === "railway12306" && store && typeof store.getState === "function" &&
        typeof store.setState === "function") {
      Map.prototype.set = nativeMapSet;
      setTimeout(function () {
        if (!episode()) return;
        var originalQuery = store.getState().executeQuery;
        var originalAddOrder = store.getState().addOrder;
        if (typeof originalQuery !== "function" || typeof originalAddOrder !== "function") return;
        var existing;
        try { existing = JSON.parse(localStorage.getItem(episode().host_app.evidence_key) || "[]"); } catch (_) { return; }
        if (!Array.isArray(existing)) return;
        var queryNumber = existing.filter(function (row) { return row.event === "query_completed"; }).length;
        var seenOrderIds = new Set((store.getState().orders || []).map(function (order) { return order.id; }));
        existing.forEach(function (row) {
          if (row.event === "order_submitted") seenOrderIds.add(row.order_id);
        });
        store.setState({
          executeQuery: async function () {
            var requested = store.getState();
            var from = requested.from, to = requested.to, date = requested.date;
            var result = await originalQuery.apply(this, arguments);
            var state = store.getState();
            if (!state._temp || state._temp.queryError || state._temp.queryLoading ||
                !state.lastQuerySummary || state.lastQuerySummary.from !== from ||
                state.lastQuerySummary.to !== to || state.lastQuerySummary.date !== date) return result;
            if (targetRoute({from: from, to: to})) {
              // Add the fixture service only after a genuine search succeeds;
              // other routes, classes and vendor services remain usable.
              store.setState({directTrains: [targetTrain()].concat(
                (state.directTrains || []).filter(function (train) { return train.trainNo !== "G123"; }))});
            }
            state = store.getState();
            append("query_completed", {query_id: "rail-query-" + (++queryNumber),
              from_station: String(from), to_station: String(to), service_date: String(date),
              train_numbers: (state.directTrains || []).map(function (train) { return String(train.trainNo); })});
            return result;
          },
          addOrder: function (order) {
            var previous = new Set((store.getState().orders || []).map(function (row) { return row.id; }));
            var result = originalAddOrder.apply(this, arguments);
            var committed = (store.getState().orders || []).find(function (row) {
              return order && row.id === order.id && !previous.has(row.id);
            });
            if (committed && !seenOrderIds.has(committed.id) && Array.isArray(committed.tickets) && committed.tickets.length) {
              seenOrderIds.add(committed.id);
              append("order_submitted", {order_id: String(committed.id), train_no: String(committed.trainNo),
                from_station: String(committed.fromStation), to_station: String(committed.toStation),
                service_date: String(committed.date),
                seat_types: committed.tickets.map(function (ticket) { return String(ticket.seatType); })});
            }
            return result;
          }
        });
        append("observer_ready", {});
      }, 0);
    }
    return nativeMapSet.call(this, key, store);
  };
})();
