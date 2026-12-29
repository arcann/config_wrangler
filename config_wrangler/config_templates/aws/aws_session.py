from typing import *

from botocore.credentials import RefreshableCredentials
from pydantic import PrivateAttr

try:
    import boto3
except ImportError:
    raise ImportError("AWS_Session requires boto3 to be installed")

if TYPE_CHECKING:
    from config_wrangler.config_templates.aws.s3_bucket import S3_Bucket, S3_Bucket_Key
    from mypy_boto3_sts import STSClient
    from mypy_boto3_sts.type_defs import PolicyDescriptorTypeTypeDef, TagTypeDef, ProvidedContextTypeDef
else:
    # Provide string values so that type hint code compiles
    STSClient = 'STSClient'
    PolicyDescriptorTypeTypeDef = 'PolicyDescriptorTypeTypeDef'
    TagTypeDef = 'TagTypeDef'
    ProvidedContextTypeDef = 'TagTypeDef'

# NOTE: If you are not seeing boto3-stubs code completion in Intellij-based IDEs,
#       please increase the intellisense filesize limit
#       e.g `idea.max.intellisense.filesize=20000` in IDE custom properties
#       (Help > Edit Custom Properties), then restart.

from config_wrangler.config_templates.credentials import Credentials
from config_wrangler.config_templates.credentials import PasswordSource


# AWSSession does not look right, so we added underscores
# noinspection PyPep8Naming
class AWS_Session(Credentials):
    """
    The settings for a boto3 session, and the base class of the other AWS templates.

    Which credentials are used depends on ``password_source``:

    * For most sources ``user_id`` is the AWS access key id and the password is the secret access key.
    * ``AWS_ASSUME_ROLE`` uses the credentials of the current environment, and assumes ``iam_role`` if it is set.
    * ``DATABRICKS_SERVICE_CREDENTIALS`` uses the Databricks service credential named by
      ``databricks_service_credential``.

    The session is created the first time it is needed (see :attr:`session`).
    """
    # sso_session: Optional[DynamicallyReferenced] = None
    region_name: Optional[str] = None

    iam_role: Optional[str] = None
    databricks_service_credential: Optional[str] = None

    _session: boto3.session.Session | None = PrivateAttr(default=None)
    _service: str | None = PrivateAttr(default=None)

    @property
    def session(self) -> boto3.session.Session:
        """
        Get the boto3 session, creating it on first access.

        The session is built according to ``password_source``: from the current environment
        (optionally assuming ``iam_role``), from Databricks service credentials, or from
        the configured user id and password.

        Returns
        -------
        boto3.session.Session
            The boto3 session for this object.

        Raises
        ------
        ValueError
            If the password source is DATABRICKS_SERVICE_CREDENTIALS but
            ``databricks_service_credential`` was not provided.
        RuntimeError
            If the password source is DATABRICKS_SERVICE_CREDENTIALS but ``databricks.sdk``
            is not available.
        """
        if self._session is None:
            if self.password_source == PasswordSource.AWS_ASSUME_ROLE:
                # Inherit role / credentials from the current environment
                args = dict()
                if self.region_name is not None:
                    args['region_name'] = self.region_name
                self._session = boto3.session.Session(
                    **args
                )
                if self.iam_role is not None:
                    self.assume_role()
            elif self.password_source == PasswordSource.DATABRICKS_SERVICE_CREDENTIALS:
                if self.databricks_service_credential is None:
                    raise ValueError(
                        "Password source = DATABRICKS_SERVICE_CREDENTIALS but databricks_service_credential "
                        "was not provided. "
                    )
                try:
                    from databricks.sdk.runtime import dbutils
                except ImportError as e:
                    raise RuntimeError(
                        "DATABRICKS_SERVICE_CREDENTIALS password mode needs to run in an environment "
                        f"that includes databricks.sdk (got {repr(e)})."
                    )
                self._session = boto3.Session(
                    botocore_session=dbutils.credentials.getServiceCredentialsProvider(
                        self.databricks_service_credential
                    ),
                    region_name=self.region_name,
                )
            else:
                self._session = boto3.session.Session(
                    aws_access_key_id=self.user_id,
                    aws_secret_access_key=self.get_password(),
                    region_name=self.region_name,
                )
            credentials = self._session.get_credentials()

            print(f"Session Credentials Provider: {credentials.method}")
            print(f"Session CredentialsRefreshable: {isinstance(credentials, RefreshableCredentials)}")
            assert self._session is not None
        return self._session

    def set_session(self, session: boto3.session.Session):
        """
        Use an existing boto3 session instead of creating a new one.

        Parameters
        ----------
        session : boto3.session.Session
            The boto3 session to use.
        """
        self._session = session

    @property
    def has_session(self) -> bool:
        """
        Check whether a boto3 session has already been created or set.

        Returns
        -------
        bool
            True if a session exists, False otherwise.
        """
        return self._session is not None

    def get_session_expiry(self):
        """
        Get the expiration time of the current session credentials.

        Returns
        -------
        datetime.datetime | None
            The credentials expiry time, or None if the credentials do not expire
            or the expiry time cannot be determined.
        """
        credentials = self.session.get_credentials()

        try:
            return credentials._expiry_time
        except AttributeError:
            pass

        # Use get_frozen_credentials() to ensure you are looking at the current set
        try:
            current_creds = credentials.get_frozen_credentials()
        except AttributeError:
            return None

        if hasattr(current_creds, 'expiry_time') and current_creds.expiry_time:
            return current_creds.expiry_time
        else:
            return None

    def _get_client(self, service: str = None):
        """
        Create a boto3 client for a service using the session and ``region_name``.

        Parameters
        ----------
        service : str, optional
            Name of the AWS service. Defaults to the service name of this class.

        Returns
        -------
        botocore.client.BaseClient
            The boto3 client for the service.
        """
        if service is None:
            service = self._service
        # noinspection PyTypeChecker
        return self.session.client(service, region_name=self.region_name)

    @property
    def client(self):
        """
        Get the boto3 client for the service of this class.

        Returns
        -------
        botocore.client.BaseClient
            The boto3 client.
        """
        return self._get_client()

    def get_service_client(self, service: str):
        """
        Get a boto3 client for any AWS service using this object's session.

        Parameters
        ----------
        service : str
            Name of the AWS service (e.g. 'sts').

        Returns
        -------
        botocore.client.BaseClient
            The boto3 client for the service.
        """
        return self._get_client(service=service)

    def _sts_assume_role(
            self,
            role_arn: str,
            role_session_name: str,
            policy_arns: Sequence[PolicyDescriptorTypeTypeDef] = ...,
            policy: str = ...,
            duration_seconds: int = ...,
            tags: Sequence[TagTypeDef] = ...,
            transitive_tag_keys: Sequence[str] = ...,
            external_id: str = ...,
            serial_number: str = ...,
            token_code: str = ...,
            source_identity: str = ...,
            provided_contexts: Sequence[ProvidedContextTypeDef] = ...
    ) -> boto3.session.Session:
        """
        Call STS AssumeRole and build a new boto3 session from the temporary credentials.

        Parameters
        ----------
        role_arn : str
            ARN of the role to assume.
        role_session_name : str
            Identifier for the assumed role session.
        policy_arns : Sequence[PolicyDescriptorTypeTypeDef], optional
            ARNs of managed policies to use as session policies.
        policy : str, optional
            Inline JSON session policy.
        duration_seconds : int, optional
            Duration of the role session in seconds.
        tags : Sequence[TagTypeDef], optional
            Session tags to pass.
        transitive_tag_keys : Sequence[str], optional
            Keys of session tags that persist through role chaining.
        external_id : str, optional
            External id required by the role trust policy.
        serial_number : str, optional
            Identification number of the MFA device.
        token_code : str, optional
            Value provided by the MFA device.
        source_identity : str, optional
            Source identity to set on the role session.
        provided_contexts : Sequence[ProvidedContextTypeDef], optional
            Context assertions to include in the role session.

        Returns
        -------
        boto3.session.Session
            A new session using the temporary credentials of the assumed role.
        """
        sts_client = self.get_service_client('sts')  # type: STSClient
        response = sts_client.assume_role(
            RoleArn=role_arn,
            RoleSessionName=role_session_name,
            PolicyArns=policy_arns,
            Policy=policy,
            DurationSeconds=duration_seconds,
            Tags=tags,
            TransitiveTagKeys=transitive_tag_keys,
            ExternalId=external_id,
            SerialNumber=serial_number,
            TokenCode=token_code,
            SourceIdentity=source_identity,
            ProvidedContexts=provided_contexts,
        )

        session = boto3.session.Session(
            aws_access_key_id=response['Credentials']['AccessKeyId'],
            aws_secret_access_key=response['Credentials']['SecretAccessKey'],
            aws_session_token=response['Credentials']['SessionToken']
        )

        return session

    def assume_role(self):
        """
        Assume the role named in ``iam_role`` and replace the current session with the result.

        See :meth:`_sts_assume_role`.
        """
        self._session = self._sts_assume_role(
            role_arn=self.iam_role,
        )

    def _get_resource(self, service: str | None = None):
        """
        Create a boto3 resource for a service using the session and ``region_name``.

        Parameters
        ----------
        service : str | None, optional
            Name of the AWS service. Defaults to the service name of this class.

        Returns
        -------
        boto3.resources.base.ServiceResource
            The boto3 resource for the service.
        """
        if service is None:
            service = self._service

        # noinspection PyTypeChecker
        return self.session.resource(service, region_name=self.region_name)

    @property
    def resource(self):
        """
        Get the boto3 resource for the service of this class.

        Returns
        -------
        boto3.resources.base.ServiceResource
            The boto3 resource.
        """
        return self._get_resource()

    def get_service_resource(self, service: str):
        """
        Get a boto3 resource for any AWS service using this object's session.

        Parameters
        ----------
        service : str
            Name of the AWS service (e.g. 's3').

        Returns
        -------
        boto3.resources.base.ServiceResource
            The boto3 resource for the service.
        """
        return self._get_resource(service=service)

    def get_copy(self, copied_by: str = 'get_copy') -> 'AWS_Session':
        """
        Create a copy of this object that shares the current session (if any).

        Parameters
        ----------
        copied_by : str, optional
            Name of the caller requesting the copy. Not used.

        Returns
        -------
        AWS_Session
            A new object of the same class with the same settings.
        """
        return self._factory(cls=self.__class__)

    def _factory(self, cls, exclude: Set[str] = None, **attributes):
        """
        Create a new object of another class from this object's settings.

        The new object is registered as a child of this object and shares the
        current session (if one exists).

        Parameters
        ----------
        cls : type
            The class of the object to create.
        exclude : Set[str], optional
            Names of settings of this object that should not be copied to the new object.
        **attributes
            Attribute values to set explicitly on the new object. These are also
            excluded from the settings copied from this object.

        Returns
        -------
        cls
            The new object, an instance of ``cls``.
        """
        if exclude is None:
            exclude = set()
        exclude.update(attributes.keys())
        new_object = cls.model_construct(
            **attributes,
            **self._dict_for_init(exclude=exclude)
        )
        self.add_child(str(cls), new_object)
        if self.has_session:
            new_object.set_session(self.session)
        return new_object

    def nav_to_bucket(self, bucket_name) -> 'S3_Bucket':
        """
        Create an :class:`~config_wrangler.config_templates.aws.s3_bucket.S3_Bucket` for a bucket.

        Parameters
        ----------
        bucket_name : str
            Name of the S3 bucket.

        Returns
        -------
        S3_Bucket
            A bucket object that shares this object's settings and session.
        """
        from config_wrangler.config_templates.aws.s3_bucket import S3_Bucket
        return self._factory(
            S3_Bucket,
            exclude={'bucket_name', 'folder', 'file_name', 'key'},
            bucket_name=bucket_name,
        )

    @staticmethod
    def split_s3_uri(s3_uri: str) -> Tuple[str, str]:
        """
        Split an S3 URI into the bucket name and the key.

        Parameters
        ----------
        s3_uri : str
            S3 URI in the form ``s3://bucket-name/key-name/file.txt``.

        Returns
        -------
        Tuple[str, str]
            The bucket name and the key. The key is an empty string if the URI has no key.

        Raises
        ------
        ValueError
            If the value does not appear to be a valid S3 URI.
        """
        parts = s3_uri.split("/", 3)
        # Note 'S3://bucket-name/key-name/file.txt'.split('/', 3)
        # Returns [ 'S3:', '', 'bucket-name', 'key-name/file.txt' ]
        if parts[0].lower() != 's3:' or parts[1] != '':
            raise ValueError(f"S3 URI '{s3_uri}' does not appear to be valid")
        if len(parts) == 3:
            return parts[2], ''
        else:
            return parts[2], parts[3]

    def nav_to_s3_link(self, s3_uri: str) -> 'S3_Bucket_Key':
        """
        Create an S3 bucket key object for an S3 URI.

        Parameters
        ----------
        s3_uri : str
            S3 URI in the form ``s3://bucket-name/key-name/file.txt``. See :meth:`split_s3_uri`.

        Returns
        -------
        S3_Bucket_Key
            The bucket object for the URI bucket, navigated to the URI key.
        """
        bucket, key = self.split_s3_uri(s3_uri)
        return self.nav_to_bucket(bucket) / key

    def get_ssm(self):
        """
        Create a :class:`~config_wrangler.config_templates.aws.ssm.SSM` object from this object's settings.

        Returns
        -------
        SSM
            An SSM object that shares this object's settings and session.
        """
        from config_wrangler.config_templates.aws.ssm import SSM
        return self._factory(
            SSM,
        )

    def get_secrets_manager(self):
        """
        Create a :class:`~config_wrangler.config_templates.aws.secrets_manager.SecretsManager` object.

        Returns
        -------
        SecretsManager
            A SecretsManager object that shares this object's settings and session.
        """
        from config_wrangler.config_templates.aws.secrets_manager import SecretsManager
        return self._factory(
            SecretsManager,
        )

    def get_request_v4_authorizer(self, service: str = None) -> 'requests.auth.AuthBase':
        """
        Create a requests authorizer that signs requests with AWS Signature Version 4.

        Parameters
        ----------
        service : str, optional
            Name of the AWS service being called. Defaults to the service name of this class.

        Returns
        -------
        requests.auth.AuthBase
            An ``AWS4Auth`` authorizer using this object's region and refreshable credentials.
        """
        from requests_aws4auth import AWS4Auth
        if service is None:
            service = self._service
        return AWS4Auth(
            region=self.region_name,
            service=service,
            refreshable_credentials=self.session.get_credentials(),
        )
