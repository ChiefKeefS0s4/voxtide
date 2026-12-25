package voxtide;

import java.lang.reflect.Field;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Proxy;
import java.util.List;
import java.util.Locale;
import java.util.function.Function;
import java.util.function.Predicate;

/**
 * A list of commands, used without needing Brigadier to build this program.
 *
 * Minecraft 26 copies its list and accepts only its own kinds of texts, rights and suggestions in it. It has official names
 * by then, so they can be used. This is called strict here.
 */
final class Tree {
    interface Action {
        void run(Object context) throws Exception;
    }

    final Object dispatcher;
    private final ClassLoader loader;
    private final ClassLoader minecraft;
    private final Class<?> builder;
    private final Class<?> command;
    private final Class<?> suggests;
    private final boolean strict;

    Tree(Object dispatcher) throws Exception {
        this(dispatcher, home(dispatcher));
    }

    private Tree(Object dispatcher, ClassLoader minecraft) throws Exception {
        this.dispatcher = dispatcher;
        this.minecraft = minecraft;
        loader = dispatcher.getClass().getClassLoader();
        builder = type("builder.ArgumentBuilder");
        command = type("Command");
        suggests = type("suggestion.SuggestionProvider");
        boolean found;
        try {
            found = game("net.minecraft.commands.ParseBox") != null;
        } catch (ClassNotFoundException older) {
            found = false;
        }
        strict = found;
    }

    /** Brigadier and the game may live in different class loaders. The consumer belongs to the game. */
    private static ClassLoader home(Object dispatcher) throws Exception {
        for (Field field : dispatcher.getClass().getDeclaredFields()) {
            if (field.getType().getSimpleName().equals("ResultConsumer")) {
                field.setAccessible(true);
                Object consumer = field.get(dispatcher);
                if (consumer != null && consumer.getClass().getClassLoader() != null) {
                    return consumer.getClass().getClassLoader();
                }
            }
        }
        return dispatcher.getClass().getClassLoader();
    }

    boolean strict() {
        return strict;
    }

    private Class<?> type(String name) throws ClassNotFoundException {
        return Class.forName("com.mojang.brigadier." + name, false, loader);
    }

    Class<?> game(String name) throws ClassNotFoundException {
        return Class.forName(name, true, minecraft);
    }

    /** An empty list of the same kind. */
    Tree trial() throws Exception {
        return new Tree(dispatcher.getClass().getConstructor().newInstance(), minecraft);
    }

    /** What Minecraft does with its finished list. */
    void build() throws Exception {
        for (String name : new String[]{"SuggestionBox", "ParseBox"}) {
            game("net.minecraft.commands." + name).getMethod("fromFullTree", dispatcher.getClass()).invoke(null, dispatcher);
        }
    }

    private Object made(Class<?> type, InvocationHandler action) {
        InvocationHandler handler = (self, method, arguments) -> {
            if (method.getDeclaringClass() == Object.class) {
                return method.getName().equals("equals") ? (Object) (self == arguments[0]) : method.getName().equals("hashCode") ? (Object) System.identityHashCode(self) : "Voxtide";
            }
            return action.invoke(self, method, arguments);
        };
        return Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type}, handler);
    }

    /** host: only for operators. allowed: the exact check, wherever the game accepts one. */
    Object literal(String name, boolean host, Predicate<Object> allowed) throws Exception {
        Object made = type("builder.LiteralArgumentBuilder").getMethod("literal", String.class).invoke(null, name);
        Object check = allowed;
        if (strict) {
            Object level = game("net.minecraft.commands.CommandPermissionLevels").getField("LEVEL_GAMEMASTERS").get(null);
            check = host ? game("net.minecraft.commands.Commands").getMethod("hasPermission", game("net.minecraft.server.permissions.PermissionCheck")).invoke(null, level) : null;
        }
        return check == null ? made : builder.getMethod("requires", Predicate.class).invoke(made, check);
    }

    Object text(String name, Function<Object, List<String>> words) throws Exception {
        Object kind = strict ? game("net.minecraft.commands.arguments.StringArgument").getMethod("greedyString").invoke(null) : type("arguments.StringArgumentType").getMethod("greedyString").invoke(null);
        Object made = type("builder.RequiredArgumentBuilder").getMethod("argument", String.class, type("arguments.ArgumentType")).invoke(null, name, kind);
        if (words == null) {
            return made;
        }
        Object provider;
        if (strict) {
            Class<?> custom = game("net.minecraft.commands.suggestions.CustomSuggestion");
            Object server = game("net.minecraft.commands.suggestions.AskServer").getField("INSTANCE").get(null);
            Object own = made(game("net.minecraft.commands.suggestions.ServerOnlyCustomSuggestion"), (self, method, arguments) -> method.getName().equals("generate") ? suggested(words, arguments) : method.getName().equals("serializable") ? server : null);
            provider = game("net.minecraft.commands.suggestions.CustomSuggestion$BrigadierWrapper").getConstructor(custom).newInstance(own);
        } else {
            provider = made(suggests, (self, method, arguments) -> suggested(words, arguments));
        }
        made.getClass().getMethod("suggests", suggests).invoke(made, provider);
        return made;
    }

    private Object suggested(Function<Object, List<String>> words, Object[] arguments) throws Exception {
        Class<?> list = type("suggestion.SuggestionsBuilder");
        Object result = arguments[arguments.length - 1];
        String typed = ((String) list.getMethod("getRemaining").invoke(result)).toLowerCase(Locale.ROOT);
        for (String word : words.apply(source(arguments[arguments.length - 2]))) {
            if (word.toLowerCase(Locale.ROOT).startsWith(typed)) {
                list.getMethod("suggest", String.class).invoke(result, word);
            }
        }
        return list.getMethod("buildFuture").invoke(result);
    }

    Object runs(Object node, Action action) throws Exception {
        return builder.getMethod("executes", command).invoke(node, made(command, (self, method, arguments) -> {
            action.run(arguments[0]);
            return 1;
        }));
    }

    void then(Object parent, Object child) throws Exception {
        builder.getMethod("then", builder).invoke(parent, child);
    }

    void register(Object node) throws Exception {
        dispatcher.getClass().getMethod("register", type("builder.LiteralArgumentBuilder")).invoke(dispatcher, node);
    }

    boolean has(String name) throws Exception {
        Object root = dispatcher.getClass().getMethod("getRoot").invoke(dispatcher);
        return type("tree.CommandNode").getMethod("getChild", String.class).invoke(root, name) != null;
    }

    void execute(String text, Object source) throws IllegalAccessException, InvocationTargetException, NoSuchMethodException {
        dispatcher.getClass().getMethod("execute", String.class, Object.class).invoke(dispatcher, text, source);
    }

    Object source(Object context) throws Exception {
        return type("context.CommandContext").getMethod("getSource").invoke(context);
    }

    String given(Object context, String name) throws Exception {
        return (String) type("context.CommandContext").getMethod("getArgument", String.class, Class.class).invoke(context, name, String.class);
    }
}