// Go Drain implementations behind the shared runner protocol:
//
//	drain-go <impl> parse|bench|load|mem FILE DEPTH ST
//
// impl: faceair | jaeyo | palanqu | kloudmate | axiomhq
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"time"

	axiom "github.com/axiomhq/drain3"
	faceair "github.com/faceair/drain"
	jaeyo "github.com/jaeyo/go-drain3/pkg/drain3"
	kloud "github.com/kloudmate/drain3"
	palanqu "github.com/palanqu/loggingdrain"
)

const unlimited = 1 << 30

func maxrss() int64 {
	var ru syscall.Rusage
	syscall.Getrusage(syscall.RUSAGE_SELF, &ru)
	if runtime.GOOS == "linux" {
		return ru.Maxrss * 1024
	}
	return ru.Maxrss // bytes on darwin
}

// A runner trains line by line and returns a key for the line's cluster.
type runner struct {
	name, version string
	train         func(line string) any        // returns cluster key
	trainAll      func(lines []string)         // batch-only implementations
	match         func(line string) (any, bool) // nil if unsupported
	clusters      func() map[any]string         // key -> final template
}

var faceairID = regexp.MustCompile(`^id=\{(\d+)\}`)

func newRunner(impl string, depth int, st float64) runner {
	switch impl {
	case "faceair":
		d := faceair.New(&faceair.Config{LogClusterDepth: depth, SimTh: st, MaxChildren: 100, ParamString: "<*>"})
		key := func(c *faceair.LogCluster) any { return faceairID.FindStringSubmatch(c.String())[1] }
		return runner{name: "faceair/drain", version: "bcc5288 (2022-02-27)",
			train: func(l string) any { return key(d.Train(l)) },
			match: func(l string) (any, bool) {
				c := d.Match(l)
				if c == nil {
					return nil, false
				}
				return key(c), true
			},
			clusters: func() map[any]string {
				out := map[any]string{}
				for _, c := range d.Clusters() {
					// String() is "id={N} : size={N} : template".
					parts := strings.SplitN(c.String(), " : ", 3)
					out[key(c)] = parts[2]
				}
				return out
			}}
	case "jaeyo":
		d, err := jaeyo.NewDrain(jaeyo.WithDepth(int64(depth)), jaeyo.WithSimTh(st), jaeyo.WithMaxChildren(100), jaeyo.WithMaxCluster(unlimited))
		if err != nil {
			panic(err)
		}
		return runner{name: "Jaeyo/go-drain3", version: "v0.1.2",
			train: func(l string) any { c, _, _ := d.AddLogMessage(l); return c.ClusterId },
			match: func(l string) (any, bool) {
				c, _ := d.Match(l, jaeyo.SearchStrategyNever)
				if c == nil {
					return nil, false
				}
				return c.ClusterId, true
			},
			clusters: func() map[any]string {
				out := map[any]string{}
				for _, c := range d.GetClusters() {
					out[c.ClusterId] = c.GetTemplate()
				}
				return out
			}}
	case "palanqu":
		m, err := palanqu.NewTemplateMiner(palanqu.WithDrainDepth(depth), palanqu.WithDrainSim(float32(st)),
			palanqu.WithDrainMaxChildren(100), palanqu.WithDrainMaxCluster(unlimited))
		if err != nil {
			panic(err)
		}
		seen := map[*palanqu.LogCluster]struct{}{}
		tpl := func(c *palanqu.LogCluster) string {
			var v struct{ LogTemplateTokens []string }
			b, _ := c.MarshalJSON()
			json.Unmarshal(b, &v)
			return strings.ReplaceAll(strings.Join(v.LogTemplateTokens, " "), "[*]", "<*>")
		}
		return runner{name: "PalanQu/LoggingDrain", version: "a719de8 (2024-10-23)",
			train: func(l string) any { c := m.AddLogMessage(l).Cluster; seen[c] = struct{}{}; return fmt.Sprintf("%p", c) },
			match: func(l string) (any, bool) {
				c := m.Match(l)
				if c == nil {
					return nil, false
				}
				return fmt.Sprintf("%p", c), true
			},
			clusters: func() map[any]string {
				out := map[any]string{}
				for c := range seen {
					out[fmt.Sprintf("%p", c)] = tpl(c)
				}
				return out
			}}
	case "kloudmate":
		cfg := kloud.DefaultDrainConfig()
		cfg.Depth, cfg.SimTh, cfg.MaxChildren = depth, st, 100
		d := kloud.NewDrain(cfg)
		return runner{name: "kloudmate/drain3", version: "bc42b50 (2026-03-04)",
			train: func(l string) any { c, _ := d.AddLogMessage(l); return c.ClusterID },
			match: func(l string) (any, bool) {
				c := d.Match(l, kloud.SearchStrategyNever)
				if c == nil {
					return nil, false
				}
				return c.ClusterID, true
			},
			clusters: func() map[any]string {
				out := map[any]string{}
				for _, c := range d.Clusters() {
					out[c.ClusterID] = c.GetTemplate()
				}
				return out
			}}
	case "axiomhq":
		cfg := axiom.DefaultConfig()
		cfg.Depth, cfg.SimilarityThreshold, cfg.MaxChildren = depth, st, 100
		cfg.MaxTokens, cfg.MaxBytes = unlimited, unlimited
		var m *axiom.Matcher
		r := runner{name: "axiomhq/drain3", version: "d1ca3e8 (2026-07-21)"}
		r.trainAll = func(lines []string) {
			var err error
			if m, err = axiom.TrainWithConfig(lines, cfg); err != nil {
				panic(err)
			}
		}
		r.match = func(l string) (any, bool) { id, ok := m.MatchID(l); return id, ok }
		r.clusters = func() map[any]string {
			out := map[any]string{}
			for _, t := range m.Templates() {
				parts := make([]string, t.TokenCount)
				k := 0
				for i := 0; i < t.TokenCount; i++ {
					if t.Params.Test(uint(i)) {
						parts[i] = "<*>"
					} else {
						parts[i] = t.Tokens[k]
						k++
					}
				}
				out[t.ID] = strings.Join(parts, " ")
			}
			return out
		}
		return r
	}
	panic("unknown impl " + impl)
}

func main() {
	impl, mode, path := os.Args[1], os.Args[2], os.Args[3]
	depth, _ := strconv.Atoi(os.Args[4])
	st, _ := strconv.ParseFloat(os.Args[5], 64)
	if mode == "mem" && impl != "axiomhq" {
		// Streamed: lines are not kept, so peak RSS is the parser's.
		rss0 := maxrss()
		r := newRunner(impl, depth, st)
		f, err := os.Open(path)
		if err != nil {
			panic(err)
		}
		sc := bufio.NewScanner(f)
		sc.Buffer(make([]byte, 1<<20), 1<<26)
		n := 0
		for sc.Scan() {
			r.train(strings.ToValidUTF8(sc.Text(), "\uFFFD"))
			n++
		}
		out, _ := json.Marshal(map[string]any{"impl": r.name, "lines": n, "clusters": len(r.clusters()), "rss_base": rss0, "rss_peak": maxrss()})
		fmt.Println(string(out))
		return
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		panic(err)
	}
	lines := strings.Split(strings.ToValidUTF8(string(raw), "\uFFFD"), "\n")
	if len(lines) > 0 && lines[len(lines)-1] == "" {
		lines = lines[:len(lines)-1]
	}
	if mode == "load" {
		fmt.Printf("{\"rss_peak\": %d, \"lines\": %d}\n", maxrss(), len(lines))
		return
	}
	r := newRunner(impl, depth, st)
	if mode == "mem" {
		// Batch-only API: the input must be held, so the baseline includes it.
		rss0 := maxrss()
		r.trainAll(lines)
		out, _ := json.Marshal(map[string]any{"impl": r.name, "lines": len(lines), "clusters": len(r.clusters()), "rss_base": rss0, "rss_peak": maxrss(), "batch": true})
		fmt.Println(string(out))
		return
	}
	if mode == "parse" {
		w := bufio.NewWriter(os.Stdout)
		defer w.Flush()
		keys := make([]string, len(lines))
		if r.trainAll != nil {
			// Batch-only API: assign lines by matching after training.
			r.trainAll(lines)
			for i, l := range lines {
				if k, ok := r.match(l); ok {
					keys[i] = fmt.Sprint(k)
				} else {
					keys[i] = "unmatched-" + strconv.Itoa(i)
				}
			}
		} else {
			for i, l := range lines {
				keys[i] = fmt.Sprint(r.train(l))
			}
		}
		for _, k := range keys {
			fmt.Fprintln(w, k)
		}
		fmt.Fprintln(w, "#TEMPLATES")
		for k, t := range r.clusters() {
			fmt.Fprintf(w, "%v\t%s\n", k, t)
		}
		return
	}
	rss0 := maxrss()
	t0 := time.Now()
	if r.trainAll != nil {
		r.trainAll(lines)
	} else {
		for _, l := range lines {
			r.train(l)
		}
	}
	t1 := time.Now()
	matched := 0
	for _, l := range lines {
		if _, ok := r.match(l); ok {
			matched++
		}
	}
	t2 := time.Now()
	out, _ := json.Marshal(map[string]any{
		"impl": r.name, "version": r.version, "lines": len(lines),
		"train_s": t1.Sub(t0).Seconds(), "match_s": t2.Sub(t1).Seconds(),
		"clusters": len(r.clusters()), "matched": matched, "rss_before": rss0, "rss_peak": maxrss(),
	})
	fmt.Println(string(out))
}
