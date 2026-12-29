from config_wrangler.config_data_loaders.base_config_data_loader import BaseConfigDataLoader
from config_wrangler.config_data_loaders.env_config_data_loader import EnvConfigDataLoader


def test_init_data_from_kwargs():
    loader = BaseConfigDataLoader(a=1)
    assert loader._init_config_data == {'a': 1}


def test_init_data_from_config_data_dict():
    loader = BaseConfigDataLoader(config_data_dict={'a': 1})
    assert loader._init_config_data == {'a': 1}
    assert str(loader).endswith('BaseConfigDataLoader(a)')


def test_init_data_merges_kwargs_and_config_data_dict():
    loader = BaseConfigDataLoader(config_data_dict={'a': 1, 'b': 2}, b=3, c=4)
    # config_data_dict takes precedence over the keyword arguments
    assert loader._init_config_data == {'a': 1, 'b': 2, 'c': 4}


def test_init_data_does_not_alias_inputs():
    config_data_dict = {'a': 1}
    loader = BaseConfigDataLoader(config_data_dict=config_data_dict, b=2)
    loader._init_config_data['c'] = 3
    assert config_data_dict == {'a': 1}


def test_env_loader_passes_config_data_dict():
    loader = EnvConfigDataLoader(config_data_dict={'a': 1})
    assert loader._init_config_data == {'a': 1}
    assert 'a' in str(loader)