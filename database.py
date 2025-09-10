
""" Databases will be named as "<name>--<date>.db". """
import os
import re
import dataset
import string
import time_utils as Time


class InterchangeableCharacters:
    def __init__(self, characters):
        if len(characters) == 2 and (isinstance(characters, (list, set, tuple))):
            self.characters = set(characters)
        else:
            raise TypeError(
                f"{characters} must be a list (or tuple or set) of TWO special characters."
            )

    @staticmethod
    def _check_len(char_):
        if len(char_) != 1:
            raise ValueError(f"{char_} must be a single character.")
        return True

    def replace_this_with(self, char_):
        if self._check_len(char_) and self.is_char_present(char_):
            return self.characters - set(char_)
        return char_

    def is_char_present(self, char_):
        if self._check_len(char_):
            return char_ in self.characters
        return False


class SpecialCharacters:
    def __init__(self, characters_list):
        self.chars = []
        for chars_ in characters_list:
            self.chars.append(InterchangeableCharacters(chars_))

    def add(self, characters):
        self.chars.append(InterchangeableCharacters(characters))

    def get_replacer(self, char_):
        replacer = ""
        for chars in self.chars:
            replacer = chars.replace_this_with(char_)
            if replacer != char_:
                return list(replacer)[0]
        return list(replacer)[0]


class DatabaseDict(dict):
    def __init__(self, **kwargs):
        super().__init__()
        self.__setitem__("Database", kwargs.get("database", None))

    def __repr__(self):
        database = self.get("Database", None)
        self.__setitem__("Connected to", database.connected_to if database else None)
        return (
            "{" + f"\"Database\": {self.get('Database')}, "
            f"\"Connected to\": {self.get('Connected to')}" + "}"
        )


databases_dict = {}


class Database:
    def __init__(self, db_name="Default.db", add_date=True, change_date=True):
        self._count = None
        self.connected_to = None
        self.database = None
        if not db_name:
            db_name = "Default.db"
        self.db_name = db_name

        if ".db" not in self.db_name:
            self.db_name += ".db"

        self.add_date = add_date
        self.change_date = change_date
        self._add_date_in_name(change_date=self.change_date)
        self.special_characters = SpecialCharacters([("_", "@"), ("-", "/")])
        self._count = self.count
        databases_dict[os.path.basename(self.db_name)] = DatabaseDict(database=self)

    @property
    def count(self):
        if not self.connected_to:
            self.connect()
        self._count = self.get_count()
        if not self._count:
            self._count = {"id": 1, "Entries": 0, "Timestamp": Time.get_date()}
        return self._count

    def check_dir(self):
        dir_name = os.path.dirname(self.db_name)
        if dir_name != "" and not os.path.exists(dir_name):
            os.makedirs(os.path.dirname(self.db_name))

    def _add_date_in_name(self, change_date=None, auto_connect=False):
        if change_date:
            self.change_date = change_date
        else:
            change_date = self.change_date
        if not self.db_name:
            self.db_name = "Default.db"

        if self.add_date:
            if "--" not in self.db_name:
                self.db_name = "--".join(
                    [
                        self.db_name.split(".db")[0],
                        Time.get_date().split("/")[0] + ".db",
                    ]
                )
            elif change_date:
                db = self.db_name.split(".db")[0].split("--")
                if Time.get_time_diff(db[1], Time.get_date().split("/")[0]).days != 0:
                    self.db_name = "--".join(
                        [
                            self.db_name.split(".db")[0].split("--")[0],
                            Time.get_date().split("/")[0] + ".db",
                        ]
                    )

        self.check_dir()

        if auto_connect and self.db_name != self.connected_to:
            self.connect()

    def get_db(self, db_name=None, set_name=True, set_date=False):
        if set_name:
            if db_name:
                self.db_name = db_name

        if not self.db_name:
            self.db_name = "Default.db"
        elif ".db" not in self.db_name:
            self.db_name += ".db"

        if set_date:
            self._add_date_in_name(change_date=set_date)

        self.check_dir()

        return self.db_name

    def _remove_date_in_name(self, db_name=None, return_val="n"):
        """return_val: "n" (only name is returned),
        "d" (only date is returned),
        "n+d" (both name and date are returned)
        """
        db = self.get_db(db_name=db_name, set_name=False, set_date=False)
        db, date = db.split(".db")[0].split("--")

        if return_val == "n+d":
            return db + ".db", date
        if return_val == "d":
            return date
        return db + ".db"

    def date_diff(self, db_name=None):
        db_date = self._remove_date_in_name(db_name=db_name, return_val="d")
        time_diff = Time.get_time_diff(_date1=db_date)

        return time_diff.days

    def connect(self, db_name=None):
        if not db_name:
            self.database = connect_to_database(self.db_name)
            self.connected_to = self.db_name
        else:
            self.database = connect_to_database(db_name)
            self.connected_to = db_name

        if self.connected_to not in os.environ.get("Connected_DBs", ""):
            os.environ[
                "Connected_DBs"
            ] = f"{self.connected_to};{os.environ.get('Connected_DBs', '')}"

    def _connections_mod(self):
        key_list = self._remove_date_in_name(db_name=self.connected_to, return_val="d")
        return key_list

    def close(self, permanent=False):
        try:
            self.database.local.conn.close()
            self.database.close()
            self.connected_to = None
            if permanent:
                self.database = None
        except AttributeError:
            pass

    def get_count(self):
        try:
            if self.connected_to:
                count = self.database["Count"].find_one(id=1)
                if count:
                    return dict(count)
                return None
            return None
        except Exception as e:
            print(f"Can't get count because of exception: {e}")
            return None

    def _count_inc(self):
        self._count["id"] = 1
        self._count["Entries"] += 1
        self._count["Timestamp"] = Time.get_date()
        self.upsert("Count", self._count, ["id"])

    @staticmethod
    def _find_char(string_):
        special_char = re.compile("[\\s" + re.escape(string.punctuation) + "]")
        matches = special_char.finditer(string_)
        return [match.group(0) for match in matches]

    def _replace_char_in_column_name(self, data):
        for_list = []
        new_data = {}
        if isinstance(data, dict):
            new_data = {}
            for_list = list(data.keys())
        elif isinstance(data, list):
            new_data = []
            for_list = data

        # for name, value in data.items():
        for name in for_list:
            chars = self._find_char(name)
            new_name = name
            for char in chars:
                replacer = self.special_characters.get_replacer(char)
                new_name = replacer.join(new_name.split(char))
            if isinstance(data, dict):
                new_data[new_name] = data[name]
            elif isinstance(data, list):
                new_data.append(new_name)

        return new_data

    def insert(self, table_name, data, ensure=None):
        self._add_date_in_name(auto_connect=True)
        if not isinstance(data, dict):
            data = dict(data)
        self.database[table_name].insert(
            self._replace_char_in_column_name(data), ensure=ensure
        )
        self._count_inc()

    def _pre_update(self, data, key):
        self._add_date_in_name(auto_connect=True)
        if not isinstance(data, dict):
            data = dict(data)
        if not isinstance(key, list):
            key = list(key)
        data = self._replace_char_in_column_name(data)
        key = self._replace_char_in_column_name(key)
        return data, key

    def update(self, table_name, data, key, ensure=None):
        data, key = self._pre_update(data, key)
        self.database[table_name].update(data, key, ensure=ensure)

    def upsert(self, table_name, data, key, ensure=None):
        data, key = self._pre_update(data, key)
        self.database[table_name].upsert(data, key, ensure=ensure)

    def upsert_many(self, table_name, rows, keys, ensure=None):
        if not isinstance(rows, list):
            rows = [rows]
        for data in rows:
            self.upsert(table_name, data, keys, ensure=ensure)

    def get(self, table_name):
        self._add_date_in_name(auto_connect=True)
        if table_name:
            if not isinstance(table_name, list):
                value = self.database[table_name].all()
                # return self._replace_char_in_column_name(dict(value))
                return value
            return [self.database[value].all() for value in table_name]
        return False

    def get_size(self, unit="MB"):
        if unit.upper() == "KB":
            divisor = 1024
        elif unit.upper() == "MB":
            divisor = 1024 * 1024
        elif unit.upper() == "GB":
            divisor = 1024 * 1024 * 1024
        else:
            divisor = 1
            unit = "Bytes"
        return str(os.path.getsize(self.db_name) / divisor) + " " + unit.upper()

    @property
    def tables(self):
        tables = self.database.tables
        tables.pop(tables.index("Count"))
        return tables

    @property
    def latest_table(self):
        tables = self.tables
        # tables.pop(tables.index("Count"))
        # tables = sorted(tables)
        return self.get(tables[-1])


def connect_to_database(database_name):
    return dataset.connect(f"sqlite:///{database_name}")


def get_connected_dbs():
    return os.environ.get("Connected_DBs", "").split(";")


def find_in_database(
    database_name: str, column_name: dict, table_name: str = None
) -> list[dict]:
    results = []
    with connect_to_database(database_name) as database:
        if table_name:
            for i in database.get_table(table_name).find(**column_name):
                results.append(i)
        else:
            for t_name in database.tables:
                if "Count" not in t_name:
                    for i in database.get_table(t_name).find(**column_name):
                        results.append(i)
                    # if results:
                    #     break
    return results
