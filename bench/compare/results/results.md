Throughput on BGL (4,747,963 lines, raw, depth 4, sim 0.4, no masking)

| implementation | language | train lines/s | match lines/s | peak RSS, streamed training | clusters |
|---|---|--:|--:|--:|--:|
| **drain3 (this crate)** | Rust | 2,241,298 | 2,442,325 | 3.3 MiB | 842 |
| [axiomhq/drain3](https://github.com/axiomhq/drain3) | Go | 1,692,101 | 1,201,807 | 1,476.4 MiB ¹ | 842 |
| [vnvo/logdrain](https://github.com/vnvo/logdrain) | Rust | 1,254,615 | 1,482,082 | 2.5 MiB | 119 |
| [drain3-js](https://www.npmjs.com/package/drain3-js) | JavaScript | 1,253,858 | no match API | 202.7 MiB | 110 |
| [drain3 0.3.0](https://crates.io/crates/drain3/0.3.0) | Rust | 654,283 | 1,044,394 | 4.2 MiB | 842 |
| [benwtrent/drain-rs](https://github.com/benwtrent/drain-rs) | Rust | 452,783 | 1,150,685 | 3.1 MiB | 538 |
| [bric3/drain-java](https://github.com/bric3/drain-java) | Java | 439,301 | 250,123 | 292.4 MiB | 842 |
| [kloudmate/drain3](https://github.com/kloudmate/drain3) | Go | 338,555 | 151,644 | 19.7 MiB | 881 |
| [Jaeyo/go-drain3](https://github.com/Jaeyo/go-drain3) | Go | 312,939 | 137,298 | 20.0 MiB | 842 |
| [PalanQu/LoggingDrain](https://github.com/PalanQu/LoggingDrain) | Go | 293,947 | 227,758 | 20.1 MiB | 842 |
| [faceair/drain](https://github.com/faceair/drain) | Go | 234,999 | 100,556 | 20.8 MiB | 842 |
| [logpai/Drain3](https://github.com/logpai/Drain3) | Python | 26,509 | 9,654 | 24.4 MiB | 842 |

¹ Batch-only API: the input is held in memory while training.

Accuracy on Loghub-2k (16 datasets, logparser benchmark settings, mean)

| implementation | grouping accuracy | parsing accuracy | templates (ground truth 1352) | identical to logpai/Drain3 |
|---|--:|--:|--:|--:|
| **drain3 (this crate)** | 0.874 | 0.399 | 1913 | 16/16 |
| [logpai/Drain3](https://github.com/logpai/Drain3) | 0.874 | 0.399 | 1913 | 16/16 |
| [bric3/drain-java](https://github.com/bric3/drain-java) | 0.874 | 0.399 | 1912 | 15/16 |
| [kloudmate/drain3](https://github.com/kloudmate/drain3) | 0.873 | 0.399 | 1914 | 13/16 |
| [PalanQu/LoggingDrain](https://github.com/PalanQu/LoggingDrain) | 0.842 | 0.369 | 1902 | 13/16 |
| [faceair/drain](https://github.com/faceair/drain) | 0.834 | 0.399 | 1913 | 12/16 |
| [Jaeyo/go-drain3](https://github.com/Jaeyo/go-drain3) | 0.834 | 0.399 | 1913 | 12/16 |
| [drain3 0.3.0](https://crates.io/crates/drain3/0.3.0) | 0.834 | 0.399 | 1911 | 11/16 |
| [axiomhq/drain3](https://github.com/axiomhq/drain3) | 0.834 | 0.399 | 1911 | 8/16 |
| [benwtrent/drain-rs](https://github.com/benwtrent/drain-rs) | 0.807 | 0.196 | 2084 | 0/16 |
| [drain3-js](https://www.npmjs.com/package/drain3-js) | 0.750 | 0.316 | 1149 | 0/16 |
| [vnvo/logdrain](https://github.com/vnvo/logdrain) | 0.745 | 0.347 | 3801 | 1/16 |

Grouping accuracy per dataset

| dataset | drain3 (this crate) | drain3 0.3.0 | logpai/Drain3 | vnvo/logdrain | benwtrent/drain-rs | faceair/drain | Jaeyo/go-drain3 | PalanQu/LoggingDrain | kloudmate/drain3 | axiomhq/drain3 | bric3/drain-java | drain3-js |
|---|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| HDFS | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 | 0.998 |
| Hadoop | 0.948 | 0.948 | 0.948 | 0.923 | 0.955 | 0.948 | 0.948 | 0.948 | 0.948 | 0.948 | 0.948 | 0.946 |
| Spark | 0.920 | 0.920 | 0.920 | 0.870 | 0.922 | 0.920 | 0.920 | 0.920 | 0.920 | 0.920 | 0.920 | 0.920 |
| Zookeeper | 0.967 | 0.967 | 0.967 | 0.966 | 0.967 | 0.967 | 0.967 | 0.967 | 0.967 | 0.967 | 0.967 | 0.963 |
| BGL | 0.963 | 0.963 | 0.963 | 0.853 | 0.964 | 0.963 | 0.963 | 0.963 | 0.963 | 0.963 | 0.963 | 0.853 |
| HPC | 0.887 | 0.887 | 0.887 | 0.897 | 0.900 | 0.887 | 0.887 | 0.887 | 0.887 | 0.887 | 0.887 | 0.887 |
| Thunderbird | 0.955 | 0.955 | 0.955 | 0.930 | 0.950 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | 0.955 | 0.922 |
| Windows | 0.997 | 0.997 | 0.997 | 0.687 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | 0.997 | 0.692 |
| Linux | 0.876 | 0.421 | 0.876 | 0.417 | 0.421 | 0.421 | 0.421 | 0.876 | 0.876 | 0.421 | 0.876 | 0.859 |
| Android | 0.857 | 0.858 | 0.857 | 0.837 | 0.837 | 0.858 | 0.858 | 0.857 | 0.857 | 0.858 | 0.857 | 0.449 |
| HealthApp | 0.780 | 0.777 | 0.780 | 0.478 | 0.863 | 0.780 | 0.780 | 0.780 | 0.780 | 0.777 | 0.780 | 0.602 |
| Apache | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| Proxifier | 0.526 | 0.526 | 0.526 | 0.025 | 0.025 | 0.526 | 0.526 | 0.025 | 0.526 | 0.526 | 0.526 | 0.025 |
| OpenSSH | 0.789 | 0.609 | 0.789 | 0.733 | 0.609 | 0.609 | 0.609 | 0.789 | 0.789 | 0.609 | 0.789 | 0.789 |
| OpenStack | 0.733 | 0.733 | 0.733 | 0.722 | 0.722 | 0.733 | 0.733 | 0.733 | 0.733 | 0.733 | 0.733 | 0.238 |
| Mac | 0.786 | 0.785 | 0.786 | 0.588 | 0.786 | 0.785 | 0.785 | 0.782 | 0.781 | 0.785 | 0.786 | 0.863 |

Machine: Apple M4, 24 GiB, Darwin 27.0.1; rustc 1.97.1 (8bab26f4f 2026-07-14); go version go1.27.3 darwin/arm64; Python 3.12.12; node v26.13.0; openjdk version "21.0.13" 2026-10-20 LTS; 2026-11-08.
