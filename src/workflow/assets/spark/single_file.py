# docs/spark/notebook.md
def write_single_file(frame, path, kind, mode="overwrite", **options):
    if mode == "errorifexists" and mssparkutils.fs.exists(path):
        raise FileExistsError(path)
    folder = path + ".parts"
    try:
        frame.coalesce(1).write.mode("overwrite").format(kind).options(**options).save(folder)
        place_part(folder, path, mode, options.get("header") is True)
    finally:
        if mssparkutils.fs.exists(folder):
            mssparkutils.fs.rm(folder, True)


def write_file_per_value(frame, path, field, kind, mode="overwrite", **options):
    folder = path + ".parts"
    value = F.col(field).cast("string")
    label = F.when(value.isNull() | (value == ""), "(blank)").otherwise(
        F.regexp_replace(value, r'[<>:"/\\|?*\x00-\x1f]', "_")
    )
    stem, suffix = os.path.splitext(path)
    try:
        (
            frame.withColumn("_file_label", label)
            .repartition("_file_label")
            .write.mode("overwrite")
            .partitionBy("_file_label")
            .format(kind)
            .options(**options)
            .save(folder)
        )
        for entry in mssparkutils.fs.ls(folder):
            if entry.isDir:
                name = entry.name.rstrip("/")
                target = stem + "_" + unquote(name.split("=", 1)[1]) + suffix
                place_part(folder + "/" + name, target, mode, options.get("header") is True)
    finally:
        if mssparkutils.fs.exists(folder):
            mssparkutils.fs.rm(folder, True)


def place_part(folder, target, mode, header):
    exists = mssparkutils.fs.exists(target)
    if exists and mode == "errorifexists":
        raise FileExistsError(target)
    parts = [entry.name for entry in mssparkutils.fs.ls(folder) if entry.name.startswith("part-")]
    if exists and mode == "append":
        with open("/lakehouse/default/" + target, "ab") as sink:
            for name in parts:
                with open("/lakehouse/default/" + folder + "/" + name, "rb") as source:
                    if header:
                        source.readline()
                    shutil.copyfileobj(source, sink)
    elif parts:
        mssparkutils.fs.mv(folder + "/" + parts[0], target, True, True)
    else:
        mssparkutils.fs.put(target, "", True)
