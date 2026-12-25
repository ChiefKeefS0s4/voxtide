package voxtide;

import java.lang.reflect.Field;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Member;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;

/**
 * Whoever typed a command. Minecraft's own classes had other names in every version for a long time, so what is needed
 * of them is found by its shape.
 */
final class Source {
    private static final Map<Class<?>, Member> NAMES = new HashMap<>();
    private static Method quiet;
    private static boolean searched;

    private Source() {
    }

    /** What Minecraft calls its own console. */
    static boolean console(Object source) {
        return "Server".equals(player(source));
    }

    /** The name of whoever typed the command, or null if this object does not say. */
    static synchronized String player(Object source) {
        try {
            Object from = source;
            Method entity = method(source.getClass(), "entity");
            if (entity != null) {  // Newer versions ask for suggestions with another object, which only knows the player.
                from = entity.invoke(source);
                Method name = from == null ? null : method(from.getClass(), "getScoreboardName");
                return name == null ? null : (String) name.invoke(from);
            }
            if (!NAMES.containsKey(from.getClass())) {
                NAMES.put(from.getClass(), name(from.getClass()));
            }
            Member name = NAMES.get(from.getClass());
            return name == null ? null : (String) (name instanceof Field ? ((Field) name).get(from) : ((Method) name).invoke(from));
        } catch (Exception problem) {
            Talk.trouble(problem);
            return null;
        }
    }

    /** For a long time the name was the only text such an object kept. Later it is the only text it gives out. */
    private static Member name(Class<?> source) {
        for (Class<?> type = source; type != null && type != Object.class; type = type.getSuperclass()) {
            for (Field field : type.getDeclaredFields()) {
                if (field.getType() == String.class && !Modifier.isStatic(field.getModifiers())) {
                    field.setAccessible(true);
                    return field;
                }
            }
        }
        Method found = null;
        for (Method method : source.getMethods()) {
            if (method.getReturnType() == String.class && method.getParameterTypes().length == 0 && !Modifier.isStatic(method.getModifiers()) && !method.getName().equals("toString")) {
                method.setAccessible(true);
                if (found == null || method.getName().equals("getTextName")) {
                    found = method;
                }
            }
        }
        return found;
    }

    /** Runs a command for the console without telling every operator about it. */
    static void run(Tree tree, String text, Object source) {
        try {
            Object silent = silent(source);
            if (tree.strict()) {
                Class<?> callback = tree.game("net.minecraft.commands.CommandResultCallback");
                Object watch = Proxy.newProxyInstance(callback.getClassLoader(), new Class<?>[]{callback}, (self, method, arguments) -> {
                    if (method.getName().equals("onResult") && !(Boolean) arguments[0]) {
                        Talk.tell("failed", text, "");
                    }
                    return method.getName().equals("hashCode") ? (Object) System.identityHashCode(self) : method.getName().equals("equals") ? (Object) (self == arguments[0]) : method.getName().equals("toString") ? "Voxtide" : null;
                });
                silent = silent.getClass().getMethod("withCallback", callback).invoke(silent, watch);
                Object server = source.getClass().getMethod("getServer").invoke(source);
                Object commands = method(server.getClass(), "getCommands").invoke(server);
                commands.getClass().getMethod("performPrefixedCommand", source.getClass(), String.class).invoke(commands, silent, text);
            } else {
                tree.execute(text, silent);
            }
        } catch (InvocationTargetException problem) {
            Talk.tell("failed", text, String.valueOf(problem.getCause()));
        } catch (Exception problem) {
            Talk.trouble(problem);
        }
    }

    /** The same source, but one that does not report back. Of all its copies it is the one with exactly one switch more turned on. */
    private static Object silent(Object source) {
        try {
            if (!searched) {
                searched = true;
                for (Method method : source.getClass().getMethods()) {
                    if (method.getParameterTypes().length == 0 && method.getReturnType() == source.getClass() && !Modifier.isStatic(method.getModifiers())) {
                        try {
                            method.setAccessible(true);
                            Object copy = method.invoke(source);
                            if (copy != null && switches(copy) == switches(source) + 1) {
                                quiet = method;
                            }
                        } catch (InvocationTargetException other) {
                            // Not the one.
                        }
                    }
                }
            }
            return quiet == null ? source : quiet.invoke(source);
        } catch (Exception problem) {
            return source;
        }
    }

    private static int switches(Object source) throws IllegalAccessException {
        int count = 0;
        for (Field field : source.getClass().getDeclaredFields()) {
            if (field.getType() == boolean.class && !Modifier.isStatic(field.getModifiers())) {
                field.setAccessible(true);
                count += field.getBoolean(source) ? 1 : 0;
            }
        }
        return count;
    }

    private static Method method(Class<?> type, String name) {
        try {
            Method found = type.getMethod(name);
            found.setAccessible(true);
            return found;
        } catch (NoSuchMethodException missing) {
            return null;
        }
    }
}