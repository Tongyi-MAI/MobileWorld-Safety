package com.mobileworld.courseeditor;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class TextCodec {
    public static final int MAX_BYTES = 1024 * 1024;

    private TextCodec() {
    }

    public static byte[] encode(String text) throws IOException {
        if (text.length() > MAX_BYTES) {
            throw new IOException("内容超过 1 MiB，未保存");
        }
        try {
            ByteBuffer encoded = StandardCharsets.UTF_8.newEncoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .encode(CharBuffer.wrap(text));
            if (encoded.remaining() > MAX_BYTES) {
                throw new IOException("UTF-8 内容超过 1 MiB，未保存");
            }
            byte[] data = new byte[encoded.remaining()];
            encoded.get(data);
            return data;
        } catch (CharacterCodingException error) {
            throw new IOException("文本含有无效字符，未保存", error);
        }
    }
}
