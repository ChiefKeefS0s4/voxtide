package voxtide;

import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Consumer;

/**
 * Puts the console's commands into Minecraft's list of commands.
 *
 * Minecraft calls setConsumer once for every new list, after the game and its mods have filled it. That is the moment to
 * add what is still missing. A command that a mod or the game already has is left alone.
 */
public final class Hook implements Consumer<Object> {
    /** One list of commands and those in it that belong to the console. Reloading data packs makes a new list. */
    private static final class Known {
        final WeakReference<Object> dispatcher;
        final Set<String> own = new HashSet<>();

        Known(Object dispatcher) {
            this.dispatcher = new WeakReference<>(dispatcher);
        }
    }

    private static final List<Known> LISTS = new ArrayList<>();

    public Hook() {
    }

    @Override
    public void accept(Object dispatcher) {
        try {
            Known known = new Known(dispatcher);
            Tree tree = new Tree(dispatcher);
            if (tree.strict()) {
                Tree trial = tree.trial();
                fill(trial, new Known(dispatcher));
                trial.build();  // If the game refused one of the commands, its own list could not be built either.
            }
            List<String> line = new ArrayList<>();
            line.add("new");
            line.add(tree.strict() ? "fixed" : "open");
            line.addAll(fill(tree, known));
            synchronized (LISTS) {
                LISTS.removeIf(each -> each.dispatcher.get() == null);
                LISTS.add(known);
            }
            Talk.tell(line.toArray(new String[0]));
        } catch (Throwable problem) {
            Talk.trouble(problem);
        }
    }

    /** Adds what is missing. The answer holds the names that were taken. */
    private static List<String> fill(Tree tree, Known known) throws Exception {
        if (!tree.has("voxtide")) {
            tree.register(internal(tree));
        }
        List<String> taken = new ArrayList<>();
        for (Map.Entry<String, State.Entry> item : State.fresh().commands.entrySet()) {
            String command = item.getKey();
            if (known.own.contains(command)) {
                continue;
            }
            if (tree.has(command)) {
                taken.add(command);
            } else {
                tree.register(built(tree, command, item.getValue()));
                known.own.add(command);
            }
        }
        return taken;
    }

    /** For the console alone: run a command quietly, and look for new commands. */
    private static Object internal(Tree tree) throws Exception {
        Object base = tree.literal("voxtide", true, Source::console);
        tree.then(base, tree.runs(tree.literal("refresh", false, null), context -> {
            if (Source.console(tree.source(context)) && !tree.strict()) {
                refresh(tree);
            }
        }));
        Object run = tree.literal("run", false, null);
        tree.then(run, tree.runs(tree.text("text", null), context -> {
            Object source = tree.source(context);
            if (Source.console(source)) {
                Source.run(tree, tree.given(context, "text"), source);
            }
        }));
        tree.then(base, run);
        return base;
    }

    private static void refresh(Tree tree) throws Exception {
        Known known = null;
        synchronized (LISTS) {
            for (Known each : LISTS) {
                known = each.dispatcher.get() == tree.dispatcher ? each : known;
            }
        }
        if (known != null) {
            List<String> line = new ArrayList<>();
            line.add("ready");
            line.addAll(fill(tree, known));
            Talk.tell(line.toArray(new String[0]));
        }
    }

    private static Object built(Tree tree, String command, State.Entry entry) throws Exception {
        Object base = tree.runs(tree.literal(command, entry.host, source -> State.fresh().allows(command, Source.player(source))),
            context -> Talk.tell("used", Source.player(tree.source(context)), command, ""));
        if (!entry.word.isEmpty()) {
            tree.then(base, tree.runs(tree.text(entry.word, source -> State.fresh().suggestions(command, Source.player(source))),
                context -> Talk.tell("used", Source.player(tree.source(context)), command, tree.given(context, entry.word))));
        }
        return base;
    }
}