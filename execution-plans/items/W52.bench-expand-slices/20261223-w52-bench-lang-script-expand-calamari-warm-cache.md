# Coptic Calamari on a reused Colab runtime

Job `20261223-074657682-W52.bench-lang-script-expand-f4c8d8` stopped at its pilot gate with 0 of 3 successful replies. The saved error records show that Calamari tried to upgrade an older checkpoint where a converted checkpoint directory already existed. The next attempts reported a missing HDF5 file. The job recorded a 0.00 CU account delta while another job was active, so usage for this run could not be isolated.

Calamari now converts a fresh copy of the verified model files for each candidate run and reuses that copy across pages. The regression test reproduces the directory collision against the previous runner and passes against the new one, including two runs through the same cache. All 11 Calamari runner tests and the benchmark export validator passed. Actual Colab OCR with the patched runner remains pending.

For the next eligible Colab slot, restage the same frozen 140-page draw with the patched runner and a fresh pack name. Keep the pilot gate and the previous error records. Collect the new run before scoring, then check N26 and N50 against the earlier diagnostic before publishing any figures.
