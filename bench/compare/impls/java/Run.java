// bric3/drain-java runner (built from source at a pinned commit by build.sh).
//   java -cp ... Run parse|bench|load|mem FILE DEPTH ST
// parseLogMessage returns nothing, so a line's cluster is looked up with
// searchLogMessage right after training it. searchLogMessage uses the training
// similarity threshold (drain-java has no exact match).
import io.github.bric3.drain.core.Drain;
import io.github.bric3.drain.core.LogCluster;
import java.io.*;
import java.lang.management.ManagementFactory;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

public class Run {
    static long maxrss() {
        // ru_maxrss via `ps` is not available portably; use the OS bean's committed + used heap as a proxy.
        try {
            Process p = new ProcessBuilder("ps", "-o", "rss=", "-p", String.valueOf(ProcessHandle.current().pid())).start();
            String s = new String(p.getInputStream().readAllBytes()).trim();
            return Long.parseLong(s) * 1024;
        } catch (Exception e) { return -1; }
    }

    public static void main(String[] a) throws Exception {
        String mode = a[0], path = a[1];
        int depth = Integer.parseInt(a[2]);
        double st = Double.parseDouble(a[3]);
        Drain d = Drain.drainBuilder().depth(depth).similarityThreshold(st).maxChildPerNode(100).build();
        if (mode.equals("mem")) {
            long rss0 = maxrss(), peak = rss0;
            int n = 0;
            try (BufferedReader r = Files.newBufferedReader(Paths.get(path), StandardCharsets.UTF_8)) {
                for (String l; (l = r.readLine()) != null; n++) {
                    d.parseLogMessage(l);
                    if ((n & 0xFFFF) == 0) peak = Math.max(peak, maxrss());
                }
            }
            peak = Math.max(peak, maxrss());
            System.out.printf("{\"impl\": \"bric3/drain-java\", \"lines\": %d, \"clusters\": %d, \"rss_base\": %d, \"rss_peak\": %d, \"sampled\": true}%n",
                n, d.clusters().size(), rss0, peak);
            return;
        }
        String text = new String(Files.readAllBytes(Paths.get(path)), StandardCharsets.UTF_8);
        List<String> lines = new ArrayList<>(Arrays.asList(text.split("\n", -1)));
        if (!lines.isEmpty() && lines.get(lines.size() - 1).isEmpty()) lines.remove(lines.size() - 1);
        if (mode.equals("load")) {
            System.out.printf("{\"rss_peak\": %d, \"lines\": %d}%n", maxrss(), lines.size());
            return;
        }
        if (mode.equals("parse")) {
            PrintWriter out = new PrintWriter(new BufferedWriter(new OutputStreamWriter(System.out, StandardCharsets.UTF_8)));
            Map<UUID, Integer> ids = new HashMap<>();
            for (String l : lines) {
                d.parseLogMessage(l);
                LogCluster c = d.searchLogMessage(l);
                out.println(c == null ? "none" : ids.computeIfAbsent(c.clusterId(), k -> ids.size() + 1));
            }
            out.println("#TEMPLATES");
            for (LogCluster c : d.clusters()) {
                Integer id = ids.get(c.clusterId());
                if (id != null) out.println(id + "\t" + String.join(" ", c.tokens()));
            }
            out.flush();
            return;
        }
        long rss0 = maxrss();
        long t0 = System.nanoTime();
        for (String l : lines) d.parseLogMessage(l);
        long t1 = System.nanoTime();
        int matched = 0;
        for (String l : lines) if (d.searchLogMessage(l) != null) matched++;
        long t2 = System.nanoTime();
        System.out.printf("{\"impl\": \"bric3/drain-java\", \"version\": \"%s\", \"lines\": %d, \"train_s\": %f, \"match_s\": %f, \"clusters\": %d, \"matched\": %d, \"rss_before\": %d, \"rss_peak\": %d}%n",
            System.getProperty("drain.version", "?"), lines.size(), (t1 - t0) / 1e9, (t2 - t1) / 1e9, d.clusters().size(), matched, rss0, maxrss());
    }
}
