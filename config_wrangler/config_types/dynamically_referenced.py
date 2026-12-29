from __future__ import annotations

from typing import TypeVar, List, Any, Callable
try:
    from typing import Unpack
except ImportError:
    Unpack = 'Unpack'


from pydantic import field_validator
# noinspection PyProtectedMember
from pydantic.fields import AliasPath, AliasChoices, _FromFieldInfoInputs
from pydantic_core import PydanticUndefined

from config_wrangler.config_templates.config_hierarchy import ConfigHierarchy
from config_wrangler.config_types.delimited_field import DelimitedListFieldInfo
from config_wrangler.validate_config_hierarchy import config_hierarchy_validator

RefConfigHierarchy = TypeVar('RefConfigHierarchy', bound=ConfigHierarchy)


class DynamicallyReferenced(ConfigHierarchy):
    """
    Represents a reference to a statically defined section of the config.
    The data type of the section can be any subclass of ConfigHierarchy.
    The validator will check that the reference exists.
    """
    ref: str

    # Note the order of decorators matters!
    # noinspection PyNestedDecorators
    @field_validator('ref')
    @classmethod
    def _validate_phase_1(cls, value):
        """
        Validate that the reference is not blank.

        Parameters
        ----------
        value : str
            The value of the ``ref`` field.

        Returns
        -------
        str
            The unchanged value.

        Raises
        ------
        ValueError
            If the value is a blank string.
        """
        if value == '':
            raise ValueError('Blank is not valid for a DynamicallyReferenced section')
        return value

    @config_hierarchy_validator
    def _validate_config_hierarchy_validator(self):
        """Validate that the reference points to an existing section by calling :meth:`get_referenced`."""
        _ = self.get_referenced()

    def get_referenced(self) -> ConfigHierarchy:
        """
        Find the section of the root config that this reference points to.

        Returns
        -------
        ConfigHierarchy
            The section found by following the dotted ``ref`` path from the root config.

        Raises
        ------
        ValueError
            If ``ref`` is not set or the referenced section is not found.
        RuntimeError
            If the root config has not been set on this object.
        """
        if self.ref is None:
            raise ValueError(f"DynamicallyReferenced {self} is not set")
        elif self._root_config is None:
            raise RuntimeError(
                "DynamicallyReferenced._root_config is none. "
                " Either the root class is not ConfigFromLoaders or "
                "ConfigFromLoaders.fill_hierarchy did not work."
            )
        else:
            parts = self.ref.split('.')

            model = self._root_config
            for part in parts:
                try:
                    model = getattr(model, part)
                except AttributeError:
                    raise ValueError(f"Referenced section {self.ref} not found in model {model}.")
            return model

    def __str__(self):
        """
        Get the string form of the reference.

        Returns
        -------
        str
            The referenced section name.
        """
        return f"{self.ref}"

    def __repr__(self):
        """
        Get a representation including the type of the referenced section.

        Returns
        -------
        str
            The class name, the reference, and the class name of the object returned by :meth:`get_referenced`.
        """
        return f"{self.__class__.__name__}({self.ref}) where get_referenced returns {self.get_referenced().__class__.__name__} instance"


class ListDynamicallyReferenced(ConfigHierarchy):
    refs: List[DynamicallyReferenced]


class DynamicFieldInfo(DelimitedListFieldInfo):
    def __init__(self, delimiter=',', **kwargs) -> None:
        """
        Create the field info for a dynamically referenced field.

        Parameters
        ----------
        delimiter : str
            The delimiter to use when parsing the value into a list.
        **kwargs
            Additional keyword arguments passed to
            :class:`~config_wrangler.config_types.delimited_field.DelimitedListFieldInfo`.
        """
        super().__init__(delimiter=delimiter, **kwargs)

    @staticmethod
    def from_field(default: Any = PydanticUndefined, **kwargs: Unpack[_FromFieldInfoInputs]) -> DynamicFieldInfo:
        """
        Create a new `FieldInfo` object with the `Field` function.

        Parameters
        ----------
        default : Any
            The default value for the field. Defaults to Undefined.
        **kwargs
            Additional arguments dictionary.

        Returns
        -------
        DynamicFieldInfo
            A new FieldInfo object with the given parameters.

        Raises
        ------
        TypeError
            If 'annotation' is passed as a keyword argument.

        Examples
        --------
        This is how you can create a field with default value

        .. code-block:: python

            import pydantic

            class MyModel(pydantic.BaseModel):
                foo: int = pydantic.Field(4)
        """
        if 'annotation' in kwargs:
            raise TypeError('"annotation" is not permitted as a DynamicFieldInfo keyword argument')
        return DynamicFieldInfo(default=default, **kwargs)


# noinspection PyPep8Naming
def DynamicField(  # noqa: C901
        default: Any = PydanticUndefined,
        *,
        default_factory: Callable[[], Any] | None = PydanticUndefined,
        alias: str | None = PydanticUndefined,
        alias_priority: int | None = PydanticUndefined,
        validation_alias: str | AliasPath | AliasChoices | None = PydanticUndefined,
        serialization_alias: str | None = PydanticUndefined,
        title: str | None = PydanticUndefined,
        description: str | None = PydanticUndefined,
        examples: list[Any] | None = PydanticUndefined,
        exclude: bool | None = PydanticUndefined,
        include: bool | None = PydanticUndefined,
        discriminator: str | None = PydanticUndefined,
        json_schema_extra: dict[str, Any] | Callable[[dict[str, Any]], None] | None = PydanticUndefined,
        frozen: bool | None = PydanticUndefined,
        validate_default: bool | None = PydanticUndefined,
        repr: bool = PydanticUndefined,
        init_var: bool | None = PydanticUndefined,
        kw_only: bool | None = PydanticUndefined,
        pattern: str | None = PydanticUndefined,
        strict: bool | None = PydanticUndefined,
        gt: float | None = PydanticUndefined,
        ge: float | None = PydanticUndefined,
        lt: float | None = PydanticUndefined,
        le: float | None = PydanticUndefined,
        multiple_of: float | None = PydanticUndefined,
        allow_inf_nan: bool | None = PydanticUndefined,
        max_digits: int | None = PydanticUndefined,
        decimal_places: int | None = PydanticUndefined,
        min_length: int | None = PydanticUndefined,
        max_length: int | None = PydanticUndefined,
        delimiter: str = ','
) -> Any:
    """
    Create a field for a `list` of objects, plus other Pydantic `Field` configuration options.

    *Pydantic standard docs*:

    Used to provide extra information about a field, either for the model schema or complex validation. Some arguments
    apply only to number fields (`int`, `float`, `Decimal`) and some apply only to `str`.

    Parameters
    ----------
    default : Any
        Default value if the field is not set.
    default_factory : Callable[[], Any] | None
        A callable to generate the default value, such as :func:`~datetime.utcnow`.
    alias : str | None
        An alternative name for the attribute.
    alias_priority : int | None
        Priority of the alias. This affects whether an alias generator is used.
    validation_alias : str | AliasPath | AliasChoices | None
        'Whitelist' validation step. The field will be the single one allowed by the alias or set of
        aliases defined.
    serialization_alias : str | None
        'Blacklist' validation step. The vanilla field will be the single one of the alias' or set
        of aliases' fields and all the other fields will be ignored at serialization time.
    title : str | None
        Human-readable title.
    description : str | None
        Human-readable description.
    examples : list[Any] | None
        Example values for this field.
    exclude : bool | None
        Whether to exclude the field from the model schema.
    include : bool | None
        Whether to include the field in the model schema.
    discriminator : str | None
        Field name for discriminating the type in a tagged union.
    json_schema_extra : dict[str, Any] | Callable[[dict[str, Any]], None] | None
        Any additional JSON schema data for the schema property.
    frozen : bool | None
        Whether the field is frozen.
    validate_default : bool | None
        Run validation that isn't only checking existence of defaults. `True` by default.
    repr : bool
        A boolean indicating whether to include the field in the `__repr__` output.
    init_var : bool | None
        Whether the field should be included in the constructor of the dataclass.
    kw_only : bool | None
        Whether the field should be a keyword-only argument in the constructor of the dataclass.
    pattern : str | None
        Pattern for strings.
    strict : bool | None
        If `True`, strict validation is applied to the field.
        See [Strict Mode](../usage/strict_mode.md) for details.
    gt : float | None
        Greater than. If set, value must be greater than this. Only applicable to numbers.
    ge : float | None
        Greater than or equal. If set, value must be greater than or equal to this. Only applicable to numbers.
    lt : float | None
        Less than. If set, value must be less than this. Only applicable to numbers.
    le : float | None
        Less than or equal. If set, value must be less than or equal to this. Only applicable to numbers.
    multiple_of : float | None
        Value must be a multiple of this. Only applicable to numbers.
    allow_inf_nan : bool | None
        Allow `inf`, `-inf`, `nan`. Only applicable to numbers.
    max_digits : int | None
        Maximum number of allow digits for strings.
    decimal_places : int | None
        Maximum number of decimal places allowed for numbers.
    min_length : int | None
        Minimum length for strings.
    max_length : int | None
        Maximum length for strings.
    delimiter : str
        delimiter to use when parsing the input value

    Returns
    -------
    Any
        A new :class:`~pydantic.fields.FieldInfo`, the return annotation is `Any` so `Field` can be used on
        type annotated fields without causing a typing error.
    """

    return DynamicFieldInfo.from_field(
        default,
        default_factory=default_factory,
        alias=alias,
        alias_priority=alias_priority,
        validation_alias=validation_alias,
        serialization_alias=serialization_alias,
        title=title,
        description=description,
        examples=examples,
        exclude=exclude,
        include=include,
        discriminator=discriminator,
        json_schema_extra=json_schema_extra,
        frozen=frozen,
        pattern=pattern,
        validate_default=validate_default,
        repr=repr,
        init_var=init_var,
        kw_only=kw_only,
        strict=strict,
        gt=gt,
        ge=ge,
        lt=lt,
        le=le,
        multiple_of=multiple_of,
        min_length=min_length,
        max_length=max_length,
        allow_inf_nan=allow_inf_nan,
        max_digits=max_digits,
        decimal_places=decimal_places,
        delimiter=delimiter,
    )
