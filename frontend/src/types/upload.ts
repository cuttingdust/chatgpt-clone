export interface AvatarPresignResponse {
  object_key: string;
  upload_url: string;
  method: "PUT";
  expires_in: number;
  public_url: string;
}

export interface AvatarConfirmResponse {
  avatar_url: string;
}
