import ast
import json
import logging
import re
import types
import typing
import warnings
from datetime import timezone, datetime
from enum import Enum, auto
from typing import *

from pydantic import BaseModel, ValidationError
from pydantic.fields import FieldInfo
from pydicti import dicti, Dicti

from config_wrangler.config_exception import ConfigError
from config_wrangler.config_types.delimited_field import DelimitedListFieldInfo
from config_wrangler.config_types.dynamically_referenced import DynamicallyReferenced, DynamicFieldInfo
if typing.TYPE_CHECKING:
    from config_wrangler.config_root import ConfigRoot


INHERITS_ATTRIBUTE_NAME = '__inherits_from__'
CLASS_ATTRIBUTE_NAME = '__config_class__'

LOG_BASE_NAME = 'config_wrangler.utils'

def get_qualified_name(
        breadcrumbs: List[str] | None,
        name: Any
) -> str:
    """

    Parameters
    ----------
    breadcrumbs:
        List of prefix breadcrumbs
    name:
        Name of this element

    Returns
    -------
    String name qualified with all breadcrumbs
    """
    if breadcrumbs is None:
        return str(name)
    else:
        def bc(breadcrumb: Any):
            if isinstance(breadcrumb, int):
                return f"[{breadcrumb}]"
            else:
                return str(breadcrumb)

        prefix = '.'.join(bc(b) for b in breadcrumbs)
        return f'{prefix}.{name}'


def is_union(cls):
    """
    Check if a type annotation is a Union (including the ``|`` operator form).

    Parameters
    ----------
    cls : Any
        The type annotation to check. If it is an ``Annotated`` type, the underlying type is checked.

    Returns
    -------
    bool
        True if the annotation is a :data:`~typing.Union` or :class:`types.UnionType`.
    """
    origin = get_origin(cls)
    if origin is Annotated:
        origin = cls.__origin__
    # Check for both Union and the | operator (UnionType)
    return origin is Union or origin is types.UnionType


def get_union_type(cls):
    """
    Get the single non-None type from a Union (e.g. the ``A`` in ``Optional[A]``).

    Parameters
    ----------
    cls : Any
        The Union type annotation.

    Returns
    -------
    Any
        The only non-None type in the Union.

    Raises
    ------
    SyntaxError
        If the Union does not have exactly one non-None type option.
    """
    base_type = None
    for union_cls in get_args(cls):
        if union_cls is None or union_cls is types.NoneType:
            # Skip None part of a Union version of Optional. e.g. Union[A, None]
            continue
        elif base_type is None:
            # If we have not already found a valid base type, set it
            base_type = union_cls
        else:
            raise SyntaxError(f"{cls} has more than none non-None type option {get_args(cls)}")
    if base_type is None:
        raise SyntaxError(f"{cls} does not have a non-None type option")
    return base_type


# Moved here because  Pydantic V2 deprecated it
def lenient_issubclass(
        cls: Any,
        class_or_tuple: Union[Type[Any], Tuple[Type[Any], ...], Set[Type[Any]], None]
) -> bool:
    """
    Check if a type annotation is a subclass, without failing on generic aliases, unions or annotated types.

    Parameters
    ----------
    cls : Any
        The class or type annotation to check. Unions are checked using their single non-None type
        (see :func:`get_union_type`) and generic aliases are checked using their origin.
    class_or_tuple : Type[Any] | Tuple[Type[Any], ...] | Set[Type[Any]] | None
        The class or classes to check against. A set is converted to a tuple.

    Returns
    -------
    bool
        True if ``cls`` is a subclass of ``class_or_tuple``.

    Raises
    ------
    TypeError
        If the origin type can not be determined from ``cls``
        (unless ``cls`` is a generic alias or union, in which case False is returned).
    """
    try:
        if class_or_tuple is None:
            return False

        if isinstance(class_or_tuple, set):
            class_or_tuple = tuple(class_or_tuple)

        if isinstance(cls, type):
            return issubclass(cls, class_or_tuple)

        if is_union(cls):
            union_type = get_union_type(cls)
            return lenient_issubclass(union_type, class_or_tuple)

        origin = get_origin(cls)
        if origin is Annotated:
            origin = cls.__origin__

        if origin is not None:
            if is_union(origin):
                return lenient_issubclass(origin, class_or_tuple)
            else:
                return issubclass(origin, class_or_tuple)
        raise TypeError(f"Could not get origin type from {type(cls)} {cls}")

    except TypeError:
        if isinstance(cls, (types.GenericAlias, types.UnionType)):
            return False
        raise


def get_inner_type(cls: Any):
    """
    Get the type arguments of a type annotation, looking inside a Union.

    Parameters
    ----------
    cls : Any
        The type annotation. For a Union, the first option is used.

    Returns
    -------
    tuple
        The type arguments (see :func:`typing.get_args`) of the annotation.

    Raises
    ------
    ValueError
        If the annotation is a Union with no contents.
    """
    if is_union(cls):
        args_list = get_args(cls)
        for inner_cls in args_list:
            return get_inner_type(inner_cls)
        raise ValueError(f"Union type with no contents: {cls}")
    else:
        return get_args(cls)


def has_sub_fields(inner_type: Type):
    """
    Check if a type has sub-fields (is a Pydantic model).

    Parameters
    ----------
    inner_type : Type
        The type to check.

    Returns
    -------
    bool
        True if the type has ``model_fields``.
    """
    return hasattr(inner_type, 'model_fields')


class TZFormatter(logging.Formatter):
    local_timezone = datetime.now(timezone.utc).astimezone().tzinfo

    @staticmethod
    def tz_aware_converter(timestamp) -> datetime:
        """
        Convert a timestamp to a datetime in the local timezone.

        Parameters
        ----------
        timestamp : float
            Seconds since the epoch.

        Returns
        -------
        datetime
            A timezone aware datetime using :attr:`TZFormatter.local_timezone`.
        """
        return datetime.fromtimestamp(timestamp, TZFormatter.local_timezone)

    def formatTime(self, record, datefmt=None):
        """
        Format the creation time of a log record using the local timezone.

        Parameters
        ----------
        record : logging.LogRecord
            The log record to get the time from.
        datefmt : str | None
            A :meth:`~datetime.datetime.strftime` format. If None, the default time and
            millisecond formats of the formatter are used.

        Returns
        -------
        str
            The formatted time.
        """
        dt = TZFormatter.tz_aware_converter(record.created)
        if datefmt is not None:
            result = dt.strftime(datefmt)
        else:
            time_part = dt.strftime(self.default_time_format)
            # Note: default_msec_format = '%s,%03d'
            assert isinstance(self.default_msec_format, str)
            result = self.default_msec_format % (time_part, record.msecs)
        return result


def merge_configs(child: MutableMapping, parent: MutableMapping) -> None:
    """
    Merge sections from a parent config into a child config, without overwriting values already in the child.

    Parameters
    ----------
    child : MutableMapping
        The config to update in place.
    parent : MutableMapping
        The config to take missing sections and values from. If None, nothing is done.
    """
    if parent is None:
        return
    for section in parent:
        if section not in child:
            child[section] = parent[section]
        else:
            if isinstance(child[section], MutableMapping):
                merge_configs(child[section], parent[section])
            else:
                pass


def resolve_variable(
        root_config_data: MutableMapping,
        variable_name: str,
        part_delimiter: Optional[str] = None
) -> Any:
    """
    Find the value of a variable name in the config data, using a case-insensitive search of each part of the name.

    Parameters
    ----------
    root_config_data : MutableMapping
        The config data to search.
    variable_name : str
        The name of the variable. It is split into parts that are looked up one level at a time.
    part_delimiter : str | None
        The delimiter between the parts of the variable name.
        If None, ':' is used if it is in the name, otherwise '.'.

    Returns
    -------
    Any
        The value found.

    Raises
    ------
    ValueError
        If any part of the variable name is not found.
    """
    if part_delimiter is None:
        if ':' in variable_name:
            part_delimiter = ':'
        else:
            part_delimiter = '.'

    variable_name_parts = variable_name.split(part_delimiter)
    result = root_config_data
    for part in variable_name_parts:
        # Change to case-insensitive dict
        if not isinstance(result, dicti):
            result = Dicti(result)

        if part in result:
            result = result[part]
        else:
            raise ValueError(f"<<{part} NOT FOUND when resolving variable with parts: {variable_name_parts}>>")
    return result


def process_errors_list(
        errors_list: list[tuple[str, str]],
        function_name: str,
):
    """
    Log a list of config errors and raise an exception if there are any.

    Parameters
    ----------
    errors_list : list[tuple[str, str]]
        The errors found as (location, error message) tuples.
    function_name : str
        Name of the processing step that found the errors. Used in the log and exception messages.

    Raises
    ------
    ValueError
        If ``errors_list`` is not empty.
    """
    if len(errors_list) > 0:
        log = logging.getLogger(__name__)
        log.error(f"{len(errors_list)} {function_name} config errors found:")
        errors_str_list = []
        indent = ' ' * 3
        for error in errors_list:
            error_msg = f"{indent}{error[0]}: {error[1]}"
            log.error(error_msg)
            errors_str_list.append(error_msg)

        errors_str = f"\n".join(errors_str_list)
        raise ValueError(f"Config {function_name} Errors (cnt={len(errors_list)}). Errors=\n{indent}{errors_str}")


_interpolation_re = re.compile(r"\${([^}]+)}")


def interpolate_value(
        *,
        value: str,
        container: MutableMapping,
        root_config_data: MutableMapping,
) -> str:
    """
    Replace ``${variable}`` references in a value with the values they refer to.

    Parameters
    ----------
    value : str
        The value that may contain variable references.
    container : MutableMapping
        The container the value is in. Used to look up variables that are not found from the root
        and variables without a section path.
    root_config_data : MutableMapping
        The root of the config data. Used to look up variables with a section path.

    Returns
    -------
    str
        The value with all variable references replaced. If the entire value is a single reference to a
        non-string value, that value is returned as is.

    Raises
    ------
    ValueError
        If value can not be interpolated
    """
    if '$' not in value:
        return value
    else:
        depth = 0
        done = False
        new_value = value
        while not done:
            done = True
            depth += 1
            variables_cnt = 0
            result_values = []
            next_start = 0
            if isinstance(new_value, str):
                for variable_found in _interpolation_re.finditer(new_value):
                    variables_cnt += 1
                    variable_name = variable_found.groups()[0]
                    var_start, var_end = variable_found.span()

                    part_delimiter = None
                    if ':' in variable_name:
                        part_delimiter = ':'

                    elif '.' in variable_name:
                        part_delimiter = '.'

                    variable_replacement = 'ERROR'
                    if part_delimiter is not None:
                        try:
                            variable_replacement = resolve_variable(
                                root_config_data,
                                variable_name,
                                part_delimiter=part_delimiter,
                            )
                        except ValueError as e1:
                            try:
                                variable_replacement = resolve_variable(
                                    container,
                                    variable_name,
                                    part_delimiter=part_delimiter,
                                )
                            except ValueError:
                                ValueError(f"<<{e1} resolving {variable_name}>>")
                    else:
                        try:
                            # Search in the local container instead of the root
                            # Change to case-insensitive dict
                            search_container = Dicti(container)
                            variable_replacement = search_container[variable_name]
                        except KeyError:
                            raise ValueError(f"<<{variable_name} NOT FOUND>>",)

                    result_values.append(new_value[next_start:var_start])
                    result_values.append(variable_replacement)
                    next_start = var_end
                if variables_cnt > 0:
                    if next_start < len(new_value):
                        result_values.append(new_value[next_start:])
                    result_values = [part for part in result_values if part != '']
                    if len(result_values) == 1:
                        new_value = result_values[0]
                        # if the value isn't a string, we can't do more interpolation on it
                        if not isinstance(new_value, str):
                            return new_value
                    else:
                        new_value = ''.join([str(v) for v in result_values])

                    if depth < 50:
                        done = False
                    else:
                        raise ValueError(
                            f"Interpolation recursion depth limit reached on value {value} "
                            f"ended processing with {new_value}"
                        )
        return new_value


class ContainerType(Enum):
    Mapping = auto()
    List = auto()
    Tuple = auto()
    Model = auto()


def set_container_value(
        container_type: ContainerType,
        container: Union[MutableMapping, List, BaseModel],
        attr: Union[str, int],
        value: Any,
        breadcrumbs: List[str] | None = None,
):
    """
    Set a value in a mapping, list or model.

    Parameters
    ----------
    container_type : ContainerType
        The kind of container being updated.
    container : MutableMapping | List | BaseModel
        The container to update.
    attr : str | int
        The key, index or attribute name to set.
    value : Any
        The value to set.
    breadcrumbs : List[str] | None
        The path to the container. Only used in error messages.

    Raises
    ------
    ValueError
        If the container type is a tuple, since it can not be updated.
    """
    if container_type == ContainerType.Mapping:
        container[attr] = value
    elif container_type == ContainerType.List:
        container[attr] = value
    elif container_type == ContainerType.Tuple:
        raise ValueError(
            f"Can't interpolate {value} inside tuple. Make it a list! See {breadcrumbs}"
        )
    else:  # Model
        if not isinstance(attr, str):
            attr = str(attr)
        setattr(container, attr, value)


def process_inheritance(
        container: Union[MutableMapping, List, BaseModel],
        *,
        root_config_data: MutableMapping,
        breadcrumbs: List[str] | None = None,
) -> List[Tuple[str, str]]:
    """
    Fill in values from the sections named by the inherits attribute, recursing into nested containers.

    Parameters
    ----------
    container : MutableMapping | List | BaseModel
        The container to process. It is updated in place.
    root_config_data : MutableMapping
        The root of the config data. Used to find the sections to inherit from.
    breadcrumbs : List[str] | None
        The path to the container. Used in error messages.

    Returns
    -------
    List[Tuple[str, str]]
        The errors found as (location, error message) tuples. These are inherit sections that could not
        be resolved, plus the errors found in nested containers.

    Raises
    ------
    ValueError
        If the container is a tuple, since it can not be updated.
    """
    errors = []
    if breadcrumbs is None:
        breadcrumbs = []
    if isinstance(container, MutableMapping):
        container_type = ContainerType.Mapping
        if INHERITS_ATTRIBUTE_NAME in container:
            inherit_from_sections_str = container[INHERITS_ATTRIBUTE_NAME]
            del container[INHERITS_ATTRIBUTE_NAME]
            inherit_from_sections = [s.strip() for s in inherit_from_sections_str.split(',')]
            for inherit_from_section_name in inherit_from_sections:
                try:
                    inherit_from_section = resolve_variable(
                        root_config_data=root_config_data,
                        variable_name=inherit_from_section_name,
                    )
                except ValueError as e:
                    errors.append(
                        (
                            get_qualified_name(breadcrumbs, inherit_from_section_name),
                            str(e),
                        )
                    )
                    continue
                sub_errors = process_inheritance(
                    container=inherit_from_section,
                    root_config_data=root_config_data,
                    breadcrumbs=breadcrumbs + [inherit_from_section_name],
                )
                errors.extend(sub_errors)
                # Add attribute values from parent class that do not already have values
                for attr, value in inherit_from_section.items():
                    if attr not in container:
                        container[attr] = value
        value_tuples = container.items()
    elif isinstance(container, list):
        container_type = ContainerType.List
        value_tuples = list(enumerate(container))
    elif isinstance(container, tuple):
        # We can't update the tuple so interpolation won't work
        # However, caller should change it to a list
        raise ValueError(
            f"Can't process inheritance values inside tuple container {container}. "
            f"Make it a list! See {breadcrumbs}"
        )
    else:
        container_type = ContainerType.Model
        value_tuples = list(container)

    for attr, value in value_tuples:
        if isinstance(value, tuple):
            warnings.warn(f"Value of {attr} changed from tuple to list")
            # Convert to a list
            value = list(value)
            try:
                set_container_value(
                    container_type=container_type,
                    container=container,
                    attr=attr,
                    value=value,
                    breadcrumbs=breadcrumbs,
                )
            except ValueError as e:
                errors.append(
                    (
                        get_qualified_name(breadcrumbs, attr),
                        str(e),
                    )
                )
                continue
        if isinstance(value, MutableMapping) or isinstance(value, BaseModel) or isinstance(value, list):
            sub_errors = process_inheritance(
                container=value,
                root_config_data=root_config_data,
                breadcrumbs=breadcrumbs + [attr]
            )
            errors.extend(sub_errors)
    return errors


def interpolate_values(
        container: MutableMapping | List | BaseModel,
        root_config_data: MutableMapping,
        breadcrumbs: list[str] | None = None,
) -> List[Tuple[str, str]]:
    """
    Replace variable references in all string values of a container, recursing into nested containers.

    Parameters
    ----------
    container : MutableMapping | List | BaseModel
        The container to process. It is updated in place.
    root_config_data : MutableMapping
        The root of the config data. Used to look up variables.
    breadcrumbs : list[str] | None
        The path to the container. Used in error messages.

    Returns
    -------
    List[Tuple[str, str]]
        The errors found as (location, error message) tuples. See :func:`interpolate_value`.

    Raises
    ------
    ValueError
        If the container is a tuple, since it can not be updated.
    """
    errors = []
    if breadcrumbs is None:
        breadcrumbs = []
    if isinstance(container, MutableMapping):
        container_type = ContainerType.Mapping
        value_tuples = container.items()
    elif isinstance(container, list):
        container_type = ContainerType.List
        value_tuples = list(enumerate(container))
    elif isinstance(container, tuple):
        # We can't update the tuple so interpolation won't work
        # However, caller should change it to a list
        raise ValueError(
            f"Can't interpolate values inside tuple container {container}. "
            f"Make it a list! See {breadcrumbs}"
        )
    else:
        container_type = ContainerType.Model
        value_tuples = list(container)

    for attr, value in value_tuples:
        if isinstance(value, tuple):
            warnings.warn(f"Value of {attr} changed from tuple to list")
            # Convert to a list
            value = list(value)
            set_container_value(
                container_type=container_type,
                container=container,
                attr=attr,
                value=value,
                breadcrumbs=breadcrumbs,
            )
        if isinstance(value, MutableMapping) or isinstance(value, BaseModel) or isinstance(value, list):
            sub_errors = interpolate_values(
                container=value,
                root_config_data=root_config_data,
                breadcrumbs=breadcrumbs + [attr]
            )
            errors.extend(sub_errors)
        elif isinstance(value, str):
            if isinstance(container, MutableMapping):
                try:
                    new_value = interpolate_value(
                        value=value,
                        container=container,
                        root_config_data=root_config_data
                    )
                    if new_value != value:
                        set_container_value(
                            container_type=container_type,
                            container=container,
                            value=new_value,
                            attr=attr,
                            breadcrumbs=breadcrumbs,
                        )
                except ValueError as e:
                    errors.append(('.'.join(breadcrumbs), str(e)))
    return errors


def parse_as_literal_or_json(value: str) -> Any:
    """
    Parse a string as a Python literal, or if that fails, as JSON.

    Parameters
    ----------
    value : str
        The string to parse.

    Returns
    -------
    Any
        The parsed value.

    Raises
    ------
    ConfigError
        If the value can not be parsed as either a Python literal or JSON.
    """
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError) as el:
        try:
            return json.loads(value)
        except ValueError as ej:
            raise ConfigError(
                f"Value {value} could not be parsed as python literal '{el}' or json '{ej}'"
            )


def parse_delimited_list(
    field_name: str,
    field_info: FieldInfo,
    field_value: str
) -> Sequence:
    """
    Parse a string value into a list.

    Parameters
    ----------
    field_name : str
        The name of the field being parsed.
    field_info : FieldInfo
        The field definition. If it is a :class:`~config_wrangler.config_types.delimited_field.DelimitedListFieldInfo`
        its delimiter is used, otherwise the delimiter is detected from the value.
        The field annotation is used to convert values to int or float.
    field_value : str
        The string to parse.

    Returns
    -------
    Sequence
        The values found. An empty string gives an empty list.
    """
    value = field_value.strip()
    if len(value) == 0:
        return []

    if isinstance(field_info, DelimitedListFieldInfo):
        delimiter = field_info.delimiter
    else:
        delimiter = None

    if delimiter is None and value[0] not in {'[', '{'}:
        # Try to automatically recognize the delimiter
        for try_delimiter in ['\n', ',', '|']:
            if try_delimiter in value:
                delimiter = try_delimiter
                break
    if delimiter is not None:
        if value[0] == delimiter:
            value = value[1:]
        result = [v.strip() for v in value.split(delimiter)]
        if lenient_issubclass(field_info.annotation, int):
            result = [int(v) for v in result]
        elif lenient_issubclass(field_info.annotation, float):
            result = [float(v) for v in result]
    else:
        try:
            result = parse_as_literal_or_json(value)
        except ValueError:
            # Single value list
            result = [value]
    return result


def full_name(parents: List[str], field_name: str):
    """
    Build the dotted name of a field from its parents.

    Parameters
    ----------
    parents : List[str]
        The names of the sections containing the field.
    field_name : str
        The name of the field.

    Returns
    -------
    str
        The parent names and field name joined by '.'.
    """
    return '.'.join(parents + [field_name])


def inherit_fill(parent_config, child_config):
    """
    Copy keys from a parent config into a child config where the child does not already have them.

    Parameters
    ----------
    parent_config : MutableMapping
        The config to copy values from.
    child_config : MutableMapping
        The config to update in place.
    """
    for inherit_key, inherit_value in parent_config.items():
        if inherit_key not in child_config:
            child_config[inherit_key] = inherit_value


def find_referenced_section(
        field_name: str,
        field_info: FieldInfo,
        parents: List[str],
        section_name: Union[str, MutableMapping],
        current_dict: MutableMapping,
        root_dict: MutableMapping
) -> MutableMapping:
    """
    Find the contents of a referenced section.

    Parameters
    ----------
    field_name : str
        The name of the field containing the reference. Used in error messages.
    field_info : FieldInfo
        The field definition. If it has a true ``inherit`` attribute, values from ``current_dict``
        are also inherited.
    parents : List[str]
        The names of the sections containing the field.
    section_name : str | MutableMapping
        The name of the section (possibly dotted). If this is not a string, it is
        assumed to already be the section contents and is returned as is.
    current_dict : MutableMapping
        The container holding the field. Searched for the section if it is not found in ``root_dict``.
    root_dict : MutableMapping
        The root of the config data. Searched first for the section.

    Returns
    -------
    MutableMapping
        The contents of the section.

    Raises
    ------
    ConfigError
        If the section does not exist.
    """
    try:
        # noinspection PyUnresolvedReferences
        inherit = field_info.inherit
    except AttributeError:
        inherit = False
    if isinstance(section_name, str):
        section_value = dict()
        section_name_parts = section_name.split('.')
        parts_used = []
        for parts_to_use in range(len(section_name_parts), 0, -1):
            section_name_2 = '.'.join(section_name_parts[:parts_to_use])
            if section_name_2 in root_dict:
                parts_used.append(tuple(section_name_2,))
                inherit_fill(root_dict[section_name_2], section_value)
            elif section_name_2 in current_dict:
                parts_used.append((*parents, section_name_2,))
                inherit_fill(current_dict[section_name_2], section_value)
        if inherit:
            inherit_fill(current_dict, section_value)
        if len(parts_used) == 0:
            raise ConfigError(
                f"{full_name(parents, field_name)} refers to section {section_name} which does not exist."
            )
        return section_value
    else:
        return section_name


def import_class(class_path: str):
    """
    Import a class from a fully qualified string path.

    Parameters
    ----------
    class_path : str
        String like "module.submodule.ClassName"

    Returns
    -------
    type
        The class object

    Example:
        >>> MyClass = import_class("my_package.my_module.MyClass")
        >>> instance = MyClass()
    """
    module_path, class_name = class_path.rsplit(".", 1)

    import importlib
    module = importlib.import_module(module_path)

    return getattr(module, class_name)


def build_referenced_objects(
    field_name: str,
    field_info: FieldInfo,
    parents: List[str],
    parent_container: MutableMapping,
    root_config_data: MutableMapping,
    list_of_sections: Sequence[str],
    inner_type: type[BaseModel],
) -> Dict[str, BaseModel]:
    """
    Build model instances for a list of referenced section names.

    Parameters
    ----------
    field_name : str
        The name of the field containing the references.
    field_info : FieldInfo
        The field definition.
    parents : List[str]
        The names of the sections containing the field.
    parent_container : MutableMapping
        The container holding the field.
    root_config_data : MutableMapping
        The root of the config data.
    list_of_sections : Sequence[str]
        The names of the referenced sections.
    inner_type : type[BaseModel]
        The model type to build for each section. For a
        :class:`~config_wrangler.config_types.dynamically_referenced.DynamicallyReferenced` subclass, only the
        reference is stored. Otherwise, inheritance and interpolation are processed and the model is built
        (using the class named by the class attribute in the section if present).

    Returns
    -------
    Dict[str, BaseModel]
        The instance built for each section name.

    Raises
    ------
    ValueError
        If the section contents fail validation.
    """
    log = logging.getLogger(f"{LOG_BASE_NAME}.build_referenced_objects")
    section_name = None
    try:
        section_contents = dict()
        for section_name in list_of_sections:
            # For DynamicallyReferenced we don't use the full value returned
            # here, but this helps us by validating the reference
            ref_section_value = find_referenced_section(
                field_name=field_name,
                field_info=field_info,
                parents=parents,
                section_name=section_name,
                current_dict=parent_container,
                root_dict=root_config_data,
            )
            if issubclass(inner_type, DynamicallyReferenced):
                # In the case of DynamicallyReferenced it refers to an existing static instance,
                # so we don't build a new instance, we instead just store the pointer.
                inner_type_instance = DynamicallyReferenced(ref=section_name)
            else:
                log.debug(f"Processing Section Inheritance for dynamic {section_name} in {parents}")
                inheritance_errors = process_inheritance(ref_section_value, root_config_data=root_config_data)
                process_errors_list(
                    errors_list=inheritance_errors,
                    function_name='Section Inheritance'
                )
                log.debug(f"Interpolating config value references for dynamic {section_name} in {parents}")
                interpolate_errors = interpolate_values(ref_section_value, root_config_data=root_config_data)
                process_errors_list(
                    errors_list=interpolate_errors,
                    function_name='Value Interpolation'
                )
                if CLASS_ATTRIBUTE_NAME in ref_section_value:
                    instance_class_name = ref_section_value[CLASS_ATTRIBUTE_NAME]
                    instance_class = import_class(instance_class_name)
                    if not issubclass(instance_class, inner_type):
                        log.warning(
                            f"{instance_class_name} got {instance_class} which is not a subclass of {inner_type}. "
                            "This could lead to errors if the class does not implement all attributes & methods."
                        )
                    # Remove the CLASS_ATTRIBUTE_NAME key & value before instantiating
                    del ref_section_value[CLASS_ATTRIBUTE_NAME]
                    # Build pydantic instance
                    inner_type_instance = instance_class(**ref_section_value)
                else:
                    # Build pydantic instance
                    inner_type_instance = inner_type(**ref_section_value)
            section_contents[section_name] = inner_type_instance
        return section_contents
    except ValidationError as e:
        raise ValueError(f"Field {full_name(parents, field_name)} error on section {section_name} = {repr(e)})")


def match_config_data_to_field(
        field_name: str,
        field_info: FieldInfo,
        field_value: object,
        parent_container: MutableMapping,
        root_config_data: MutableMapping | None,
        parents: List[str],
):
    """
    Convert the raw config value of a field into the form expected by Pydantic.

    Strings for list, tuple, dict, set and frozenset fields are parsed, and references to sections are
    replaced with the objects built from them (see :func:`build_referenced_objects`).

    Parameters
    ----------
    field_name : str
        The name of the field.
    field_info : FieldInfo
        The field definition.
    field_value : object
        The raw value from the config data.
    parent_container : MutableMapping
        The container holding the field.
    root_config_data : MutableMapping | None
        The root of the config data.
    parents : List[str]
        The names of the sections containing the field.

    Returns
    -------
    object
        The converted value. Values of types not handled here are returned as is.

    Raises
    ------
    SyntaxError
        If the field annotation has an unsupported combination of inner types.
    ValueError
        If a tuple field has a different number of values than expected.
    ConfigError
        If a dict field value can not be parsed as a literal or as a list of section references.
    """
    if lenient_issubclass(field_info.annotation, (str, int, float)):
        pass
    elif lenient_issubclass(field_info.annotation, list):
        if isinstance(field_value, str):
            field_value = parse_delimited_list(field_name, field_info, field_value)

        inner_type_args = get_inner_type(field_info.annotation)
        if len(inner_type_args) > 1:
            raise SyntaxError(
                f"{full_name(parents, field_name)} has type {field_info.annotation} "
                f"with more than one inner type {inner_type_args}"
            )
        elif len(inner_type_args) == 1:
            inner_type = inner_type_args[0]
            if has_sub_fields(inner_type):
                assert (
                    isinstance(field_value, Sequence)
                    and not isinstance(field_value, str)
                    and all(isinstance(section, str) for section in field_value)
                ), (
                    f"{full_name(parents, field_name)} must be a sequence of section name strings, "
                    f"got {field_value!r}"
                )
                ref_object_dict = build_referenced_objects(
                    field_name=field_name,
                    field_info=field_info,
                    parents=parents,
                    parent_container=parent_container,
                    root_config_data=root_config_data or {},
                    list_of_sections=field_value,
                    inner_type=inner_type,
                )
                field_value = list(ref_object_dict.values())
    elif lenient_issubclass(field_info.annotation, tuple):
        if isinstance(field_value, str):
            field_value = parse_delimited_list(field_name, field_info, field_value)

        # See docs for Tuple annotations
        # https://docs.python.org/3/library/typing.html#annotating-tuples
        inner_type_args = get_inner_type(field_info.annotation)
        if len(inner_type_args) == 0:
            # Nothing to do for untyped tuple container
            pass
        elif len(inner_type_args) == 2 and inner_type_args[1] == Ellipsis:
            inner_type = inner_type_args[0]
            if has_sub_fields(inner_type):
                assert (
                        isinstance(field_value, Sequence)
                        and not isinstance(field_value, str)
                        and all(isinstance(section, str) for section in field_value)
                ), (
                    f"{full_name(parents, field_name)} must be a sequence of section name strings, "
                    f"got {field_value!r}"
                )
                ref_object_dict = build_referenced_objects(
                    field_name=field_name,
                    field_info=field_info,
                    parents=parents,
                    parent_container=parent_container,
                    root_config_data=root_config_data or {},
                    list_of_sections=field_value,
                    inner_type=inner_type,
                )
                field_value = list(ref_object_dict.values())
        elif isinstance(field_value, Sized) and len(inner_type_args) != len(field_value):
            raise ValueError(
                f"{full_name(parents, field_name)} has type {field_info.annotation} "
                f"expects {len(inner_type_args)} values but got {len(field_value)} values."
            )
        else:
            assert (
                    isinstance(field_value, Sequence)
                    and not isinstance(field_value, str)
                    and all(isinstance(section, str) for section in field_value)
            ), (
                f"{full_name(parents, field_name)} must be a sequence of section name strings, "
                f"got {field_value!r}"
            )
            new_field_values = list()
            for inner_type, value in zip(inner_type_args, field_value):
                if has_sub_fields(inner_type):
                    ref_object_dict = build_referenced_objects(
                        field_name=field_name,
                        field_info=field_info,
                        parents=parents,
                        parent_container=parent_container,
                        root_config_data=root_config_data or {},
                        list_of_sections=[value],
                        inner_type=inner_type,
                    )
                    new_field_values.append(ref_object_dict[value])
                else:
                    new_field_values.append(value)
            field_value = new_field_values
    elif lenient_issubclass(field_info.annotation, dict):
        if isinstance(field_value, str):
            try:
                field_value = parse_as_literal_or_json(field_value)
            except ValueError as e:
                try:
                    list_of_sections = parse_delimited_list(field_name, field_info, field_value)
                    inner_type_args = get_inner_type(field_info.annotation)
                    if len(inner_type_args) != 2:
                        raise SyntaxError(
                            f"{full_name(parents, field_name)} has type {field_info.annotation} "
                            f"without exactly 2 inner types {inner_type_args}"
                        )
                    elif len(inner_type_args) == 2:
                        inner_type1 = inner_type_args[0]
                        if inner_type1 != str:
                            raise SyntaxError(
                                f"{full_name(parents, field_name)} has type {field_info.annotation} "
                                f"with the first inner type not being str (it is {inner_type1})"
                            )
                        inner_type2 = inner_type_args[1]
                        if has_sub_fields(inner_type2):
                            ref_object_dict = build_referenced_objects(
                                field_name=field_name,
                                field_info=field_info,
                                parents=parents,
                                parent_container=parent_container,
                                root_config_data=root_config_data or {},
                                list_of_sections=list_of_sections,
                                inner_type=inner_type2,
                            )
                            field_value = ref_object_dict
                except ValueError as e2:
                    raise ConfigError(
                        f"Field {full_name(parents, field_name)}"
                        f"Tried as list of section references and got error {e2}.\n"
                        f"Also tried as literal and got {e}"
                    )
    elif lenient_issubclass(field_info.annotation, set):
        if isinstance(field_value, str):
            field_value = set(
                parse_delimited_list(
                    field_name=field_name,
                    field_info=field_info,
                    field_value=field_value
                )
            )
    elif lenient_issubclass(field_info.annotation, frozenset):
        if isinstance(field_value, str):
            field_value = frozenset(
                parse_delimited_list(
                    field_name=field_name,
                    field_info=field_info,
                    field_value=field_value
                )
            )

    # In all cases not explicitly matched above, we'll let pydantic parse it as is
    return field_value


def match_config_data_to_model(
        model: type['ConfigRoot'],
        config_data: MutableMapping,
        root_config_data: MutableMapping | None = None,
        parents=None
):
    """
    Update config data in place so that it matches the fields of a model.

    Field names are matched case-insensitively (and by dotted section names), and the values
    are converted using :func:`match_config_data_to_field_or_submodel`.

    Parameters
    ----------
    model : type[ConfigRoot]
        The model class to match the data to.
    config_data : MutableMapping
        The config data for the model. If None, nothing is done.
    root_config_data : MutableMapping | None
        The root of the config data. Defaults to ``config_data``.
    parents : List[str] | None
        The names of the sections containing the model. Defaults to an empty list.

    Returns
    -------
    MutableMapping | None
        The updated ``config_data``, or None if ``config_data`` is None.
    """
    if config_data is None:
        return

    if parents is None:
        parents = []

    if root_config_data is None:
        root_config_data = config_data

    # Make mappings from lower case names to actual config field names
    config_name_map = {key.lower(): key for key in config_data}
    root_config_name_map = {key.lower(): key for key in root_config_data}

    # Scan all model fields to look for values in the MutableMapping
    for field_name_outer, field_info in model.model_fields.items():
        # Check for either a direct name match or a case in-sensitive match
        field_name = field_info.alias or field_name_outer
        field_lower = field_name.lower()

        if field_lower in config_name_map:
            found = True
            source_field_name = config_name_map[field_lower]
            if source_field_name != field_name:
                config_data[field_name] = config_data[source_field_name]
                del config_data[source_field_name]
        else:
            found = False

        # Check for nested objects set using top level dotted names (e.g. [parent.child])
        # (either a direct name match or a case in-sensitive match)
        if not found and len(parents) > 0:
            section_name = '.'.join(parents + [field_name])
            section_name_lower = section_name.lower()
            if section_name in root_config_data:
                found = True
                # Copy data into place where pydantic will expect it
                config_data[field_name] = root_config_data[section_name]
            elif section_name_lower in root_config_name_map:
                found = True
                section_name = root_config_name_map[section_name_lower]
                # Copy data into place where pydantic will expect it
                config_data[field_name] = root_config_data[section_name]

        if found:
            updated_value = match_config_data_to_field_or_submodel(
                field_name=field_name,
                field_info=field_info,
                parent_container=config_data,
                root_config_data=root_config_data,
                parents=parents + [field_name]
            )
            config_data[field_name] = updated_value
    return config_data


def match_config_data_to_field_or_submodel(
        field_name: str,
        field_info: FieldInfo,
        parent_container: MutableMapping,
        root_config_data: MutableMapping | None = None,
        parents=None
):
    """
    Convert the config value of a field, treating fields that are models as sub-sections.

    Parameters
    ----------
    field_name : str
        The name of the field.
    field_info : FieldInfo
        The field definition.
    parent_container : MutableMapping
        The container holding the field.
    root_config_data : MutableMapping | None
        The root of the config data.
    parents : List[str] | None
        The names of the sections containing the field, including the field itself.

    Returns
    -------
    Any
        The updated value for the field.
        See :func:`match_config_data_to_model` and :func:`match_config_data_to_field`.

    Raises
    ------
    ValueError
        If a field that is a model is not found in the container,
        or a :class:`~config_wrangler.config_types.dynamically_referenced.DynamicFieldInfo` field has an
        unexpected type.
    """
    if field_info.annotation is not None and has_sub_fields(field_info.annotation):
        if field_name not in parent_container:
            raise ValueError(f"Field {full_name(parents or [], field_name)} not found.")

        if isinstance(field_info, DynamicFieldInfo):
            # noinspection PyTypeChecker
            ref_object_dict = build_referenced_objects(
                field_name=field_name,
                field_info=field_info,
                parents=parents,
                parent_container=parent_container,
                root_config_data=root_config_data,
                list_of_sections=[parent_container[field_name]],
                inner_type=field_info.annotation,
            )
            if lenient_issubclass(field_info.annotation, BaseModel):
                updated_value = list(ref_object_dict.values())[0]
            elif lenient_issubclass(field_info.annotation, list):
                updated_value = list(ref_object_dict.values())
            elif lenient_issubclass(field_info.annotation, set):
                updated_value = set(ref_object_dict.values())
            elif lenient_issubclass(field_info.annotation, frozenset):
                updated_value = frozenset(ref_object_dict.values())
            elif lenient_issubclass(field_info.annotation, dict):
                updated_value = ref_object_dict
            else:
                raise ValueError(
                    f"Field {full_name(parents or [], field_name)} "
                    f"DynamicFieldInfo type {field_info.annotation} not expected"
                )
        else:
            # noinspection PyTypeChecker
            updated_value = match_config_data_to_model(
                model=field_info.annotation,
                config_data=parent_container[field_name],
                root_config_data=root_config_data,
                parents=parents
            )
    else:
        updated_value = match_config_data_to_field(
            field_name=field_name,
            field_info=field_info,
            field_value=parent_container[field_name],
            parent_container=parent_container,
            root_config_data=root_config_data,
            parents=parents or []
        )
    return updated_value


def walk_model(
        model: type['ConfigRoot'],
        parents=None
):
    """
    Walk all of the fields in a model, including those in nested models.

    Parameters
    ----------
    model : type[ConfigRoot]
        The model class to walk.
    parents : List[str] | None
        The names of the sections containing the model. Defaults to an empty list.

    Yields
    ------
    tuple[str, FieldInfo, List[str]]
        The name, definition and parent section names of each field that is not itself a model.
    """
    if parents is None:
        parents = []

    # Scan all model fields to look for values in the MutableMapping
    for field_name, field_info in model.model_fields.items():
        if field_info.annotation is not None and has_sub_fields(field_info.annotation):
            # noinspection PyTypeChecker
            yield from walk_model(
                model=field_info.annotation,
                parents=parents + [field_name]
            )
        else:
            yield field_name, field_info, parents
