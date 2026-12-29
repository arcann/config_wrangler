from typing import TYPE_CHECKING, List

from pydantic import PrivateAttr

from config_wrangler.config_templates.aws.aws_session import AWS_Session

if TYPE_CHECKING:
    # https://youtype.github.io/boto3_stubs_docs/mypy_boto3_ssm/
    from mypy_boto3_ssm.client import SSMClient
    from mypy_boto3_ssm.type_defs import (
        GetParameterResultTypeDef,
        GetParametersResultTypeDef,
        GetParametersByPathResultTypeDef,
    )


class SSM(AWS_Session):
    """
    The settings for connecting to AWS Systems Manager (SSM) Parameter Store, with methods to read parameters.

    A ``region_name`` is required.
    See :class:`SSM_Parameter` for a config section that is tied to one parameter.
    """
    _service: str = PrivateAttr(default='ssm')
    # Region is not optional for SSM
    region_name: str

    @property
    def client(self) -> 'SSMClient':
        """
        Get the boto3 SSM client.

        Returns
        -------
        SSMClient
            The boto3 SSM client.
        """
        return super().client

    def get_parameters_response(
            self,
            names: List[str],
            with_decryption: bool = True,
    ) -> 'GetParametersResultTypeDef':
        """
        Get the full SSM response for several parameters.

        Parameters
        ----------
        names : List[str]
            Names of the parameters to get.
        with_decryption : bool, optional
            Whether to decrypt SecureString values. Default is True.

        Returns
        -------
        GetParametersResultTypeDef
            The response from the SSM get_parameters call.
        """
        return self.client.get_parameters(
            Names=names,
            WithDecryption=with_decryption,
        )

    def get_parameters(
            self,
            names: List[str],
            with_decryption: bool = True,
    ) -> dict:
        """
        Get the values of several parameters.

        See :meth:`get_parameters_response`.

        Parameters
        ----------
        names : List[str]
            Names of the parameters to get.
        with_decryption : bool, optional
            Whether to decrypt SecureString values. Default is True.

        Returns
        -------
        dict
            Mapping of parameter name to parameter value.
        """
        response = self.get_parameters_response(names=names, with_decryption=with_decryption)
        return {entry['Name']: entry['Value'] for entry in response['Parameters']}

    def get_parameters_by_path_response(
            self,
            path: str,
            recursive: bool = True,
            with_decryption: bool = True,
    ) -> 'GetParametersByPathResultTypeDef':
        """
        Get the full SSM response for the parameters under a path.

        Parameters
        ----------
        path : str
            Hierarchy path of the parameters to get.
        recursive : bool, optional
            Whether to also get parameters in nested levels below the path. Default is True.
        with_decryption : bool, optional
            Whether to decrypt SecureString values. Default is True.

        Returns
        -------
        GetParametersByPathResultTypeDef
            The response from the SSM get_parameters_by_path call.
        """
        return self.client.get_parameters_by_path(
            Path=path,
            Recursive=recursive,
            WithDecryption=with_decryption,
        )

    def get_parameters_by_path(
            self,
            path: str,
            recursive: bool = True,
            with_decryption: bool = True,
    ) -> dict:
        """
        Get the values of the parameters under a path.

        See :meth:`get_parameters_by_path_response`.

        Parameters
        ----------
        path : str
            Hierarchy path of the parameters to get.
        recursive : bool, optional
            Whether to also get parameters in nested levels below the path. Default is True.
        with_decryption : bool, optional
            Whether to decrypt SecureString values. Default is True.

        Returns
        -------
        dict
            Mapping of parameter name to parameter value.
        """
        response = self.get_parameters_by_path_response(
            path=path,
            recursive=recursive,
            with_decryption=with_decryption,
        )
        return {
            entry['Name']: entry['Value']
            for entry in response['Parameters']
        }

    def get_parameter_response(
            self,
            name: str,
            with_decryption: bool = True,
    ) -> 'GetParameterResultTypeDef':
        """
        Get the full SSM response for a single parameter.

        Parameters
        ----------
        name : str
            Name of the parameter to get.
        with_decryption : bool, optional
            Whether to decrypt SecureString values. Default is True.

        Returns
        -------
        GetParameterResultTypeDef
            The response from the SSM get_parameter call.
        """
        return self.client.get_parameter(
            Name=name,
            WithDecryption=with_decryption,
        )

    def get_parameter_value(
            self,
            name: str,
            with_decryption: bool = True,
    ) -> str:
        """
        Get the value of a single parameter.

        See :meth:`get_parameter_response`.

        Parameters
        ----------
        name : str
            Name of the parameter to get.
        with_decryption : bool, optional
            Whether to decrypt SecureString values. Default is True.

        Returns
        -------
        str
            The parameter value.
        """
        ssm_response = self.get_parameter_response(name, with_decryption)
        return ssm_response['Parameter']['Value']


# noinspection PyPep8Naming
class SSM_Parameter(SSM):
    """
    A single Systems Manager parameter, identified by ``parameter_name``. See :meth:`get_value`.
    """
    parameter_name: str

    def get_value(self):
        """
        Get the value of the configured parameter.

        See :meth:`SSM.get_parameter_value`.

        Returns
        -------
        str
            The value of the parameter named by ``parameter_name``.
        """
        return self.get_parameter_value(self.parameter_name)
