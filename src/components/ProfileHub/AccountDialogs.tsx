import React, { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Dialog, DialogHeader, DialogTitle, DialogDescription, DialogContent, DialogFooter, Input } from '../ui/tailwind';
import PasswordStrengthIndicator from '../ui/PasswordStrengthIndicator';
import OptimizedImage from '../ui/OptimizedImage';
import { changeEmail, changePassword, verify2FASetup } from '../../api/api';
import { getApiErrorMessage } from '../../api/errorUtils';

/**
 * The account dialogs on the profile page. Each keeps its own form, errors
 * and loading, calls the server itself, and tells the page how it went: the
 * page shows the message and updates the signed-in user.
 */
interface AccountDialogProps {
  open: boolean;
  onClose: () => void;
  /** A Swedish message for the page to show. */
  onFailed: (message: string) => void;
}

const validateEmail = (email: string): string | null => {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  if (!email) return 'E-postadress krävs';
  if (!emailRegex.test(email)) return 'Ogiltig e-postadress';
  return null;
};

export const ChangeEmailDialog: React.FC<AccountDialogProps & { onChanged: (newEmail: string) => void }> = ({
  open, onClose, onChanged, onFailed,
}) => {
  const { t } = useTranslation();
  const [form, setForm] = useState({ newEmail: '', password: '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);

  const submit = async () => {
    setErrors({});
    const { newEmail, password } = form;

    const emailError = validateEmail(newEmail);
    if (emailError) {
      setErrors({ newEmail: emailError });
      return;
    }

    if (!password) {
      setErrors({ password: 'Nuvarande lösenord krävs' });
      return;
    }

    setLoading(true);
    try {
      await changeEmail(newEmail, password);
      setForm({ newEmail: '', password: '' });
      onChanged(newEmail);
    } catch (error: unknown) {
      onFailed(getApiErrorMessage(error, 'Kunde inte ändra e-post'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>{t('profileHub.changeEmailTitle')}</DialogTitle>
        <DialogDescription>{t('profileHub.changeEmailDesc')}</DialogDescription>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          <Input
            label={t('profileHub.newEmail')}
            type="email"
            value={form.newEmail}
            onChange={(e) => setForm({ ...form, newEmail: e.target.value })}
            error={errors.newEmail}
            required
          />
          <Input
            label={t('profileHub.currentPassword')}
            type="password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            error={errors.password}
            required
          />
        </div>
      </DialogContent>
      <DialogFooter>
        <Button variant="outline" onClick={onClose}>
          {t('common.cancel')}
        </Button>
        <Button
          variant="primary"
          onClick={submit}
          disabled={loading}
        >
          {loading ? t('profileHub.changing') : t('profileHub.changeEmail')}
        </Button>
      </DialogFooter>
    </Dialog>
  );
};

const validatePasswordFull = (password: string): string | null => {
  if (!password) return 'Lösenord krävs';
  if (password.length < 8) return 'Lösenord måste vara minst 8 tecken';
  if (!/[A-Z]/.test(password)) return 'Lösenord måste innehålla stor bokstav';
  if (!/[a-z]/.test(password)) return 'Lösenord måste innehålla liten bokstav';
  if (!/\d/.test(password)) return 'Lösenord måste innehålla siffra';
  if (!/[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]/.test(password)) return 'Lösenord måste innehålla specialtecken';
  return null;
};

const EMPTY_PASSWORD_FORM = { currentPassword: '', newPassword: '', confirmPassword: '' };

export const ChangePasswordDialog: React.FC<AccountDialogProps & { onChanged: () => void }> = ({
  open, onClose, onChanged, onFailed,
}) => {
  const { t } = useTranslation();
  const [form, setForm] = useState(EMPTY_PASSWORD_FORM);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);

  const submit = async () => {
    setErrors({});
    const { currentPassword, newPassword, confirmPassword } = form;

    if (!currentPassword) {
      setErrors({ currentPassword: 'Nuvarande lösenord krävs' });
      return;
    }

    // Full validation on submit
    const passwordError = validatePasswordFull(newPassword);
    if (passwordError) {
      setErrors({ newPassword: passwordError });
      return;
    }

    if (newPassword !== confirmPassword) {
      setErrors({ confirmPassword: 'Lösenorden matchar inte' });
      return;
    }

    setLoading(true);
    try {
      await changePassword(currentPassword, newPassword);
      setForm(EMPTY_PASSWORD_FORM);
      onChanged();
    } catch (error: unknown) {
      onFailed(getApiErrorMessage(error, 'Kunde inte ändra lösenord'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>{t('profileHub.changePasswordTitle')}</DialogTitle>
        <DialogDescription>{t('profileHub.changePasswordDesc')}</DialogDescription>
      </DialogHeader>
      <DialogContent>
        <div className="space-y-4">
          <Input
            label={t('profileHub.currentPassword')}
            type="password"
            value={form.currentPassword}
            onChange={(e) => setForm({ ...form, currentPassword: e.target.value })}
            error={errors.currentPassword}
            required
          />
          <Input
            label={t('profileHub.newPassword')}
            type="password"
            value={form.newPassword}
            onChange={(e) => setForm({ ...form, newPassword: e.target.value })}
            error={errors.newPassword}
            helperText={t('registerForm.passwordHelp')}
            required
          />

          {/* Password Strength Indicator */}
          {form.newPassword && (
            <div className="mt-2">
              <PasswordStrengthIndicator 
                password={form.newPassword}
                showStrength={true}
              />
            </div>
          )}

          <Input
            label={t('profileHub.confirmNewPassword')}
            type="password"
            value={form.confirmPassword}
            onChange={(e) => setForm({ ...form, confirmPassword: e.target.value })}
            error={errors.confirmPassword}
            required
          />
        </div>
      </DialogContent>
      <DialogFooter>
        <Button variant="outline" onClick={onClose}>
          {t('common.cancel')}
        </Button>
        <Button
          variant="primary"
          onClick={submit}
          disabled={loading}
        >
          {loading ? t('profileHub.changing') : t('profileHub.changePassword')}
        </Button>
      </DialogFooter>
    </Dialog>
  );
};

export const TwoFactorSetupDialog: React.FC<AccountDialogProps & {
  /** The QR code from the setup call; until it is there the dialog shows that it is configuring. */
  qrCode?: string | undefined;
  onVerified: () => void;
}> = ({ open, onClose, qrCode, onVerified, onFailed }) => {
  const { t } = useTranslation();
  const [form, setForm] = useState({ code: '' });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);

  const submit = async () => {
    setErrors({});
    const { code } = form;

    if (!code || code.length !== 6 || !/^\d{6}$/.test(code)) {
      setErrors({ code: 'Ange en giltig 6-siffrig kod' });
      return;
    }

    setLoading(true);
    try {
      await verify2FASetup(code);
      setForm({ code: '' });
      onVerified();
    } catch (error: unknown) {
      onFailed(getApiErrorMessage(error, 'Kunde inte verifiera 2FA'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose}>
      <DialogHeader onClose={onClose}>
        <DialogTitle>{t('profileHub.enable2FATitle')}</DialogTitle>
        <DialogDescription>{t('profileHub.enable2FADesc')}</DialogDescription>
      </DialogHeader>
      <DialogContent>
        {qrCode ? (
          <div className="space-y-4">
            <div className="flex justify-center">
              <OptimizedImage
                src={qrCode}
                alt="2FA QR-kod"
                width={220}
                height={220}
                sizes="220px"
                className="border border-gray-300 dark:border-gray-600 rounded-lg"
                placeholder="blur"
              />
            </div>
            <p className="text-sm text-gray-600 dark:text-gray-400 text-center">
              {t('profileHub.scanQR')}
            </p>
            <Input
              label={t('profileHub.verificationCode')}
              type="text"
              value={form.code}
              onChange={(e) => setForm({ code: e.target.value.replace(/\D/g, '').slice(0, 6) })}
              error={errors.code}
              placeholder="000000"
              maxLength={6}
              required
            />
          </div>
        ) : (
          <div className="text-center py-8">
            <p className="text-gray-600 dark:text-gray-400">{t('profileHub.configuring')}</p>
          </div>
        )}
      </DialogContent>
      <DialogFooter>
        <Button variant="outline" onClick={onClose}>
          {t('common.cancel')}
        </Button>
        <Button
          variant="primary"
          onClick={submit}
          disabled={loading || !qrCode}
        >
          {loading ? t('profileHub.verifying') : t('profileHub.enable2FA')}
        </Button>
      </DialogFooter>
    </Dialog>
  );
};
