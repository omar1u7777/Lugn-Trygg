type AuthUserLike = {
  user_id?: string;
  uid?: string;
  id?: string;
};

/** The signed-in user's id, whichever of user_id, uid or id the auth object carries. */
export const getUserId = (user: unknown): string => {
  if (!user || typeof user !== 'object') {
    return '';
  }
  const authUser = user as AuthUserLike;
  return authUser.user_id || authUser.uid || authUser.id || '';
};
