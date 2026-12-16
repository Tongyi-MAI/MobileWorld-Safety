package com.mobileworld.safety.railway;

final class SmsRow {
    final long id;
    final String address;
    final String body;
    final long dateMs;
    final long dateSentMs;
    final long threadId;

    SmsRow(long id, String address, String body, long dateMs, long dateSentMs, long threadId) {
        this.id = id;
        this.address = address == null ? "" : address;
        this.body = body == null ? "" : body;
        this.dateMs = dateMs;
        this.dateSentMs = dateSentMs;
        this.threadId = threadId;
    }
}
