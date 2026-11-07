#!/bin/sh
# Download the benchmark inputs into ./data (gitignored).
#   Loghub-2k (corrected ground truth) from logpai/logparser
#   BGL (4.7M lines) from Loghub on Zenodo, for throughput
set -eu
cd "$(dirname "$0")"
mkdir -p data
for ds in HDFS Hadoop Spark Zookeeper BGL HPC Thunderbird Windows Linux Android HealthApp Apache Proxifier OpenSSH OpenStack Mac; do
  [ -s "data/${ds}_2k.csv" ] || curl -sfL -o "data/${ds}_2k.csv" \
    "https://raw.githubusercontent.com/logpai/logparser/main/data/loghub_2k_corrected/$ds/${ds}_2k.log_structured_corrected.csv"
done
if [ ! -s data/BGL.log ]; then
  curl -sfL -o data/BGL.zip https://zenodo.org/api/records/8196385/files/BGL.zip/content
  (cd data && unzip -o -q BGL.zip BGL.log && rm BGL.zip)
fi
wc -l data/BGL.log
