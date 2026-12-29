from typing import TYPE_CHECKING, Union


from pydantic import PrivateAttr
from config_wrangler.config_templates.aws.aws_session import AWS_Session

try:
    import boto3
    from botocore.exceptions import ClientError
except ImportError:
    raise ImportError("Lambda requires boto3 to be installed")

if TYPE_CHECKING:
    # https://youtype.github.io/boto3_stubs_docs/mypy_boto3_s3/client/
    from mypy_boto3_lambda import LambdaClient
    from mypy_boto3_lambda.type_defs import InvocationResponseTypeDef, InvokeWithResponseStreamResponseTypeDef


class Lambda(AWS_Session):
    """
    The settings for connecting to AWS Lambda, with methods to invoke functions.

    See :meth:`invoke_function` and :meth:`invoke_with_response_stream`.
    """
    _service: str = PrivateAttr(default='lambda')

    @property
    def client(self) -> 'LambdaClient':
        """
        Get the boto3 Lambda client.

        Returns
        -------
        LambdaClient
            The boto3 Lambda client.
        """
        return super().client

    def invoke_function(
            self,
            function_name: str,
            invocation_type: str = 'RequestResponse',
            qualifier: str = ...,
            payload: Union[str, bytes] = ...,
            client_context: str = ...,
            include_log_tail: bool = False,
    ) -> 'InvocationResponseTypeDef':
        """
        Invoke a Lambda function.

        Parameters
        ----------
        function_name : str
            Name, ARN or partial ARN of the function.
        invocation_type : str, optional
            Invocation type: 'RequestResponse' (default), 'Event' or 'DryRun'.
        qualifier : str, optional
            Version or alias of the function. Not sent if not provided.
        payload : Union[str, bytes], optional
            JSON payload for the function. A string is encoded as UTF-8.
            Not sent if not provided.
        client_context : str, optional
            Base64-encoded client context to pass to the function. Not sent if not provided.
        include_log_tail : bool, optional
            If True, request the last 4 KB of the execution log in the response.

        Returns
        -------
        InvocationResponseTypeDef
            The response from the Lambda invoke call.
        """
        if isinstance(payload, str):
            payload = payload.encode('utf-8')

        kwargs = {}
        if qualifier is not ...:
            kwargs['Qualifier'] = qualifier
        if payload is not ...:
            kwargs['Payload'] = payload
        if include_log_tail:
            kwargs['LogType'] = 'Tail'
        if client_context is not ...:
            kwargs['ClientContext'] = client_context

        # noinspection PyTypeChecker
        return self.client.invoke(
            FunctionName=function_name,
            InvocationType=invocation_type,
            **kwargs
        )

    def invoke_with_response_stream(
            self,
            function_name: str,
            invocation_type: str = 'RequestResponse',
            qualifier: str = ...,
            payload: Union[str, bytes] = ...,
            client_context: str = ...,
            include_log_tail: bool = False,
            ) -> 'InvokeWithResponseStreamResponseTypeDef':
        """
        Invoke a Lambda function and stream the response.

        Parameters
        ----------
        function_name : str
            Name, ARN or partial ARN of the function.
        invocation_type : str, optional
            Invocation type: 'RequestResponse' (default) or 'DryRun'.
        qualifier : str, optional
            Version or alias of the function. Not sent if not provided.
        payload : Union[str, bytes], optional
            JSON payload for the function. A string is encoded as UTF-8.
            Not sent if not provided.
        client_context : str, optional
            Base64-encoded client context to pass to the function. Not sent if not provided.
        include_log_tail : bool, optional
            If True, request the last 4 KB of the execution log in the response.

        Returns
        -------
        InvokeWithResponseStreamResponseTypeDef
            The response from the Lambda invoke_with_response_stream call.
        """
        if isinstance(payload, str):
            payload = payload.encode('utf-8')

        kwargs = {}
        if qualifier is not ...:
            kwargs['Qualifier'] = qualifier
        if payload is not ...:
            kwargs['Payload'] = payload
        if include_log_tail:
            kwargs['LogType'] = 'Tail'
        if client_context is not ...:
            kwargs['ClientContext'] = client_context

        # noinspection PyTypeChecker
        return self.client.invoke_with_response_stream(
            FunctionName=function_name,
            InvocationType=invocation_type,
            **kwargs
        )
