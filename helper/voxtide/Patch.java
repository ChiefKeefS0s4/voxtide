package voxtide;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;

/**
 * Adds one call to the end of the method setConsumer: "this list of commands is finished".
 *
 * The call only names classes of Java itself. So it works no matter which mod loader keeps which classes apart.
 */
final class Patch {
    private static final String METHOD = "setConsumer";
    private static final String FORM = "(Lcom/mojang/brigadier/ResultConsumer;)V";

    private final ByteArrayOutputStream added = new ByteArrayOutputStream();
    private final DataOutputStream pool = new DataOutputStream(added);
    private int next;

    private Patch(int next) {
        this.next = next;
    }

    static byte[] apply(byte[] file) throws IOException {
        DataInputStream in = new DataInputStream(new ByteArrayInputStream(file));
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(result);
        out.writeInt(in.readInt());
        out.writeInt(in.readInt());
        int count = in.readUnsignedShort();
        String[] texts = new String[count];
        int start = file.length - in.available();
        for (int index = 1; index < count; index++) {
            int tag = in.readUnsignedByte();
            switch (tag) {
                case 1:
                    texts[index] = in.readUTF();
                    break;
                case 5:
                case 6:
                    in.readLong();
                    index++;  // Long numbers take two places.
                    break;
                case 7:
                case 8:
                case 16:
                case 19:
                case 20:
                    in.readUnsignedShort();
                    break;
                case 15:
                    in.readUnsignedByte();
                    in.readUnsignedShort();
                    break;
                default:
                    in.readInt();
            }
        }
        int end = file.length - in.available();
        Patch patch = new Patch(count);
        byte[] call = patch.call();
        out.writeShort(patch.next);
        out.write(file, start, end - start);
        out.write(patch.added.toByteArray());

        copy(in, out, 6);  // Access, own name and parent.
        int interfaces = in.readUnsignedShort();
        out.writeShort(interfaces);
        copy(in, out, interfaces * 2);
        boolean done = false;
        for (int kind = 0; kind < 2; kind++) {  // Fields, then methods.
            int members = in.readUnsignedShort();
            out.writeShort(members);
            for (int member = 0; member < members; member++) {
                copy(in, out, 2);
                int name = in.readUnsignedShort();
                int form = in.readUnsignedShort();
                out.writeShort(name);
                out.writeShort(form);
                boolean wanted = kind == 1 && METHOD.equals(texts[name]) && FORM.equals(texts[form]);
                int attributes = in.readUnsignedShort();
                out.writeShort(attributes);
                for (int attribute = 0; attribute < attributes; attribute++) {
                    int title = in.readUnsignedShort();
                    int size = in.readInt();
                    byte[] data = new byte[size];
                    in.readFully(data);
                    if (wanted && "Code".equals(texts[title])) {
                        data = extended(data, call);
                        done = true;
                    }
                    out.writeShort(title);
                    out.writeInt(data.length);
                    out.write(data);
                }
            }
        }
        copy(in, out, in.available());
        if (!done) {
            throw new IOException("Minecraft builds its list of commands in another way");
        }
        return result.toByteArray();
    }

    private static byte[] extended(byte[] data, byte[] call) throws IOException {
        DataInputStream in = new DataInputStream(new ByteArrayInputStream(data));
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        DataOutputStream out = new DataOutputStream(result);
        out.writeShort(Math.max(2, in.readUnsignedShort()));
        copy(in, out, 2);
        byte[] code = new byte[in.readInt()];
        in.readFully(code);
        if ((code[code.length - 1] & 0xFF) != 0xB1) {
            throw new IOException("Minecraft's list of commands ends in another way");
        }
        code[code.length - 1] = 0;  // Nothing to do here. The notes about variables end at this place, so an instruction has to begin after it.
        out.writeInt(code.length + call.length);
        out.write(code);
        out.write(call);
        copy(in, out, in.available());
        return result.toByteArray();
    }

    /** ((Consumer) ClassLoader.getSystemClassLoader().loadClass("voxtide.Hook").newInstance()).accept(this) */
    private byte[] call() throws IOException {
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        DataOutputStream code = new DataOutputStream(result);
        code.writeByte(0xB8);
        code.writeShort(method(10, "java/lang/ClassLoader", "getSystemClassLoader", "()Ljava/lang/ClassLoader;"));
        code.writeByte(0x13);
        code.writeShort(named(8, "voxtide.Hook"));
        code.writeByte(0xB6);
        code.writeShort(method(10, "java/lang/ClassLoader", "loadClass", "(Ljava/lang/String;)Ljava/lang/Class;"));
        code.writeByte(0xB6);
        code.writeShort(method(10, "java/lang/Class", "newInstance", "()Ljava/lang/Object;"));
        code.writeByte(0xC0);
        code.writeShort(named(7, "java/util/function/Consumer"));
        code.writeByte(0x2A);
        code.writeByte(0xB9);
        code.writeShort(method(11, "java/util/function/Consumer", "accept", "(Ljava/lang/Object;)V"));
        code.writeByte(2);
        code.writeByte(0);
        code.writeByte(0xB1);
        return result.toByteArray();
    }

    private int text(String text) throws IOException {
        pool.writeByte(1);
        pool.writeUTF(text);
        return next++;
    }

    private int named(int tag, String text) throws IOException {
        int name = text(text);
        pool.writeByte(tag);
        pool.writeShort(name);
        return next++;
    }

    private int method(int tag, String type, String name, String form) throws IOException {
        int owner = named(7, type);
        int first = text(name);
        int second = text(form);
        pool.writeByte(12);
        pool.writeShort(first);
        pool.writeShort(second);
        int pair = next++;
        pool.writeByte(tag);
        pool.writeShort(owner);
        pool.writeShort(pair);
        return next++;
    }

    private static void copy(DataInputStream in, DataOutputStream out, int size) throws IOException {
        byte[] data = new byte[size];
        in.readFully(data);
        out.write(data);
    }
}